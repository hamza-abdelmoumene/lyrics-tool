"""
LRC Visualizer - Main display loop
Synchronizes lyrics with media player
"""
import signal
import threading
import time
from bisect import bisect_right
from pathlib import Path
from typing import List, NamedTuple, Optional, Tuple

from .keyinput import KeyReader
from .sync import QuantumDetector


class LyricLine(NamedTuple):
    """One line ready to display. ``words`` is its real word timing, if known."""

    time: float
    text: str
    words: Tuple[Tuple[float, str], ...] = ()


class SyncData:
    """Shared state between the monitor thread and the display loop.

    Deliberately lock-free: every field is a single word (a flag, a string, or
    an immutable PlayerState reference) written by one side and read by the
    other, so under CPython's GIL each access is atomic. The only contended
    flags (``should_resync``, ``paused``) are idempotent — the worst a race can
    cause is one extra, harmless re-anchor — so a mutex would add risk (a lock
    held across the render loop) for no correctness gain.
    """

    def __init__(self):
        self.latest = None  # most recent PlayerState from the monitor thread
        self.should_resync: bool = False
        self.running: bool = True
        self.current_title: Optional[str] = None
        self.current_artist: Optional[str] = None  # None = don't compare
        self.paused: bool = False
        # Position granularity of the current player: 1.0 when it reports whole
        # seconds (cmus), 0.0 when precise. Learned by the monitor thread.
        self.quantum: float = 0.0


def position_monitor(sync_data: SyncData, get_state_func):
    """Background thread that flags when the display loop must re-anchor.

    One playerctl call per tick detects three events — track change, pause/
    unpause and seek — and raises ``should_resync``. The latest snapshot is
    stashed in ``sync_data.latest`` so the display loop can re-anchor from it
    without spawning another subprocess.
    """
    expected_pos = None
    last_sample = None
    quantum = QuantumDetector()

    while sync_data.running:
        time.sleep(0.12)  # snappy track-change / seek detection

        state = get_state_func()
        if state is None:
            continue
        sync_data.quantum = quantum.update(state.position)
        sync_data.latest = state

        # Track change → display loop reloads lyrics and re-announces.
        if sync_data.current_title and _is_other_track(
                state, sync_data.current_artist, sync_data.current_title):
            sync_data.should_resync = True
            expected_pos = None
            last_sample = None
            continue

        if state.status == 'Paused':
            if not sync_data.paused:
                sync_data.paused = True
                sync_data.should_resync = True
            expected_pos = None
            last_sample = None
            continue

        if sync_data.paused:  # just resumed
            sync_data.paused = False
            sync_data.should_resync = True

        # Seek detection: compare the reported position against where
        # free-running playback should be since the previous sample. A coarse
        # player's truncated position legitimately lags by up to one quantum,
        # so widen the tolerance by it or every second tick reads as a seek.
        if expected_pos is not None and last_sample is not None:
            expected = expected_pos + (state.sampled_at - last_sample)
            if abs(state.position - expected) > 0.5 + sync_data.quantum:
                sync_data.should_resync = True

        expected_pos = state.position
        last_sample = state.sampled_at


def _is_other_track(state, artist: Optional[str], title: Optional[str]) -> bool:
    """Whether ``state`` is a different song from ``artist`` / ``title``.

    The title alone isn't enough: every other album opens with an "Intro".
    """
    if state.title != title:
        return True
    return artist is not None and (getattr(state, 'artist', None) or '') != artist


def _index_for(lines, pos: float) -> int:
    """Index of the last lyric line whose timestamp is <= pos.

    Returns -1 when ``pos`` precedes the first line (song intro), so the loop
    can show a blank screen instead of flashing the first line early.
    """
    return bisect_right([line[0] for line in lines], pos) - 1


def load_lines(artist: str, title: str, lrc_dir: Path, is_wlrc: bool = False,
               fetched: Optional[Path] = None) -> Optional[List[LyricLine]]:
    """Resolve playable lines for the track, or None.

    Fast and filesystem-only: a local lookup (with an in-memory phrase→word
    fallback for word mode), or a path already produced by the background fetch.
    Never touches the network itself.
    """
    from .audio import find_lrc_for_audio
    from .parser import parse_lrc
    from .processor_main import phrases_to_words
    from .visualizer_player import get_audio_file_info

    lookup = get_audio_file_info() or Path(title)
    lrc = fetched or find_lrc_for_audio(lookup, lrc_dir, artist, title, is_wlrc=is_wlrc)
    to_words = False
    if not lrc and is_wlrc:
        # Derive word timing from a phrase-level .lrc, so word mode works offline
        # for any cached song.
        lrc = find_lrc_for_audio(lookup, lrc_dir, artist, title, is_wlrc=False)
        to_words = True
    if not lrc:
        return None
    try:
        lines = parse_lrc(lrc)
    except OSError:
        return None
    if to_words:
        lines = phrases_to_words(lines)
    return [LyricLine(ln['timestamp'], ln['text'], tuple(ln.get('words', ())))
            for ln in lines] or None


# Tracks we've already failed to find lyrics for → when. Spares the network a
# request per display tick, but only for a while: the miss may just have been a
# dropped connection.
_no_lyrics_cache: dict = {}
_MISS_TTL = 300.0


def fetch_lyrics_on_the_fly(artist: str, title: str, lrc_dir: Path, is_wlrc: bool = False) -> Optional[Path]:
    """Fetch synced lyrics for the playing track and save/process them in lrc_dir."""
    from .puller import find_lyrics
    from .visualizer_player import get_track_full

    cache_key = (artist.lower(), title.lower())
    missed_at = _no_lyrics_cache.get(cache_key)
    if missed_at is not None and time.monotonic() - missed_at < _MISS_TTL:
        return None

    # Album + duration straight from the player make for an exact match — as
    # long as it is still on the song we were asked about.
    album = duration = None
    full = get_track_full()
    if full and (full[0], full[1]) == (artist, title):
        _, _, album, duration = full

    content = find_lyrics(artist, title, album, duration)
    path = store_lyrics(content, artist, title, lrc_dir, is_wlrc) if content else None
    if path is None:
        _no_lyrics_cache[cache_key] = time.monotonic()
    return path


def store_lyrics(content: str, artist: str, title: str, lrc_dir: Path,
                 is_wlrc: bool = False, split: bool = True) -> Optional[Path]:
    """Save synced ``content`` for the track in ``lrc_dir``; returns the file.

    ``split`` breaks long lines into phrases, as ``lyricsooo-cook`` would. The
    untouched original goes to the sibling ``raw`` directory, but only in the
    standard layout: a directory the user picked has no such sibling to assume.
    """
    from .parser import parse_lrc_text, write_lrc
    from .paths import processed_dir
    from .processor_main import phrases_to_words, process_long_phrases

    # Clean filename to avoid invalid characters
    def clean_filename(name):
        return "".join(c for c in name if c.isalnum() or c in (' ', '-', '_', '.')).strip()

    # Leave room for the extension within the usual 255-byte limit.
    stem = f"{clean_filename(artist)} - {clean_filename(title)}"
    stem = stem.encode('utf-8')[:240].decode('utf-8', 'ignore')
    path = lrc_dir / f"{stem}{'.wlrc' if is_wlrc else '.lrc'}"

    lines = parse_lrc_text(content)
    if not lines:
        return None
    try:
        lrc_dir.mkdir(parents=True, exist_ok=True)
        if lrc_dir == processed_dir():
            raw_dir = lrc_dir.parent / "raw"
            raw_dir.mkdir(parents=True, exist_ok=True)
            (raw_dir / f"{stem}.lrc").write_text(content, encoding='utf-8')
        if split:
            lines = process_long_phrases(lines, total_duration=lines[-1]['timestamp'] + 10.0)
        if is_wlrc:
            lines = phrases_to_words(lines)
        write_lrc(path, lines)
        return path
    except OSError:
        return None


# Built-in head-start applied to every line, in seconds. Positive shows lyrics
# earlier than the raw player position; negative, later.
#
# Default 0.0 deliberately matches what the desktop media widget shows: it
# highlights the lyric for the player's *raw* MPRIS position, so a non-zero lead
# here is precisely what made the terminal lyrics run ahead of the widget. Any
# read-ahead is now a per-taste choice, dialled live with the +/- keys (which
# persist) or pinned with ``--offset`` / ``$LYRICSOOO_LYRIC_LEAD``.
def _default_lead() -> float:
    """Built-in lead, overridable via ``$LYRICSOOO_LYRIC_LEAD`` (seconds)."""
    import os
    raw = os.environ.get('LYRICSOOO_LYRIC_LEAD')
    if raw:
        try:
            return float(raw)
        except ValueError:
            pass
    return 0.0


LYRIC_LEAD = _default_lead()

KEY_HELP = (' [q]uit  [r]eveal  [n]otes  [x] surrounding lines  '
            '[c]ard  [-]/[+] sync  [0] reset ')

# Step (seconds) each +/- keypress slides the lyrics while playing.
NUDGE_STEP = 0.05

# How far (seconds) the playback estimate may slip back behind the current
# line's start before the display actually steps back to the previous line.
BACKSTEP_TOLERANCE = 0.4


def _load_saved_offset() -> float:
    """Read the persisted live-nudge offset (seconds), or 0.0 if unset."""
    from .paths import sync_offset_file
    try:
        return float(sync_offset_file().read_text().strip())
    except Exception:
        return 0.0


def _save_offset(value: float) -> None:
    """Persist the live-nudge offset so it survives the next launch."""
    from .paths import sync_offset_file, ensure_dir
    try:
        path = sync_offset_file()
        ensure_dir(path.parent)
        path.write_text(f'{value:.3f}\n')
    except Exception:
        pass


# Live sync-nudge keys are read through the cross-platform ``keyinput.KeyReader``
# (POSIX termios + Windows msvcrt, no-op without a TTY).


def run_visualizer(
    lrc_dir: Path,
    audio_dir: Optional[Path] = None,
    is_wlrc: bool = False,
    font_data: dict = None,
    refresh_rate: float = 0.05,
    sync_offset: float = 0.0,
    cover_color: bool = True,
    notes: bool = True,
    banner_hold: float = 1.5,
    color_provider=None,
    reveal: str = "standard",
    context: bool = False,
):
    """Run the LRC visualizer main loop.

    On every track change the song's name is announced as a full-screen card —
    tinted with the album cover's dominant colour (white text on dark covers,
    dark text on light ones) — then its lyrics start in lock-step with the
    audio on the default terminal background, with music notes drifting behind
    them.

    Sync is closed-loop: a :class:`~lyrics_tool.sync.PlaybackClock` keeps a
    smooth estimate of the player's position and continuously eases itself onto
    fresh MPRIS samples fed by the monitor thread, so lyrics track the same
    timeline the desktop media widget shows instead of drifting off a single
    noisy anchor. Lines still flip on the monotonic clock between samples, so the
    player is never polled per frame.

    ``sync_offset`` shifts lyrics in seconds (positive = earlier, negative =
    later) and stacks on the built-in :data:`LYRIC_LEAD` plus any live nudge the
    user has saved. While playing, the ``+`` / ``-`` keys slide the lyrics in
    real time and persist the choice; ``0`` clears it. ``context`` sets the
    previous and next lines dimly above and below. See :data:`KEY_HELP` for the
    other live keys.
    """
    from .visualizer_player import get_state, get_art_url, is_ad
    from .visualizer_display import (
        display_lyrics, display_waiting, display_now_playing,
        display_now_playing_glitch, display_ad, display_searching, display_no_lyrics,
        get_terminal_size, hide_cursor, show_cursor, clear_screen,
        flash_sync, flash_message, clear_sync_hud, enter_screen, leave_screen,
    )
    from .theme_source import make_color_provider, NullColorProvider
    from .effects import NoteField, REVEALS, line_effect_color, effect_animating
    from .karaoke import progress, word_edges
    from .sync import PlaybackClock

    # Reveal effect: 'typewriter' drives the char-by-char line selection; 'fade' /
    # 'glow' are colour-only overlays applied per frame below; 'standard' is instant.
    effect = reveal or "standard"

    # Fixed part of the head-start: built-in lead + the pinned --offset. The live
    # +/- keys add a saved nudge on top (``user_nudge``); ``lead`` is always the
    # sum of the two and is recomputed whenever the nudge changes.
    base_lead = LYRIC_LEAD + sync_offset
    user_nudge = _load_saved_offset()
    lead = base_lead + user_nudge

    # Background note field; recomputed at a calm cadence so the diff-renderer
    # can skip frames in between (smooth motion, negligible CPU).
    note_field = NoteField()
    NOTE_DT = 0.12

    # How long the *settled* now-playing card stays up before lyrics take over.
    # Timed from after the glitch resolves (see below), so the clean title is
    # always visible for this long regardless of how slow the cover/lyric
    # lookups are — that's what stops the card from flashing past. Floored so a
    # tiny value still shows a readable title.
    BANNER_HOLD = max(0.45, banner_hold)

    # Where colours come from. Default 'art' = portable album-art tint; the CLI
    # may inject any other source (pywal / caelestia / a JSON theme file) via
    # ``color_provider``. ``--no-cover-color`` forces colours off entirely.
    if not cover_color:
        color_provider = NullColorProvider()
    elif color_provider is None:
        color_provider = make_color_provider('art')

    enter_screen()
    hide_cursor()
    clear_screen()
    display_waiting()

    sync_data = SyncData()

    monitor_thread = threading.Thread(
        target=position_monitor,
        args=(sync_data, get_state),
        daemon=True,
    )
    monitor_thread.start()

    # The smooth, self-correcting playback estimate every painted line reads
    # from. Fed fresh MPRIS samples each frame so it tracks the player's own
    # timeline instead of drifting off a single anchor.
    clock = PlaybackClock()

    def _anchor_clock(state):
        """Hard-set the clock from a fresh snapshot; mirror the paused flag."""
        paused = state.status == 'Paused'
        clock.reset(state.position, state.sampled_at, playing=not paused,
                    quantum=sync_data.quantum)
        sync_data.paused = paused

    # Live keyboard control (sync nudge). A no-op off a TTY; put the terminal in
    # cbreak on enter and always restore it in ``finally``.
    key_reader = KeyReader()
    key_reader.__enter__()

    # A closed terminal or a `kill` must restore the screen like Ctrl+C does.
    # (Signal handlers can only be installed from the main thread.)
    old_handlers = {}
    if threading.current_thread() is threading.main_thread():
        for name in ('SIGTERM', 'SIGHUP'):
            sig = getattr(signal, name, None)
            if sig is not None:
                old_handlers[sig] = signal.signal(
                    sig, lambda *_: setattr(sync_data, 'running', False))

    try:
        last_track = None      # (artist, title) currently on screen
        # Album-cover accent the current track's lyrics are painted in (None =
        # default terminal colour, e.g. cover_color off or art/Pillow missing).
        lyric_color = None
        # Card + lyric colours for the current track, filled by the colour
        # provider (album art off-thread, or a live theme file). Any field may
        # stay None, meaning "use the terminal default".
        color_holder = {'card_bg': None, 'card_fg': None, 'lyric': None}
        fetch_holder = None   # off-thread on-the-fly lyric fetch for the current track
        steady_until = 0.0    # monotonic instant the settled title card may hand off
        idle_phase = 0        # animation tick for the waiting / ad / searching screens
        hud_until = 0.0       # monotonic instant the bottom-row overlay hides
        hud_paint = None      # repaints that overlay
        shown_text = ''       # the lyric on screen, for the card key

        def _notes_now():
            """Current ambient-note positions for an idle screen, or None."""
            if not notes:
                return None
            cols, rows = get_terminal_size()
            return note_field.positions(cols, rows, time.monotonic())

        def _sync_colors():
            """Pull the latest colours from the provider into the holders.

            Returns True when the lyric tint changed, so the caller can force a
            repaint. Cheap to call every frame: album-art is a resolved-flag
            check; theme files are an mtime-gated stat.
            """
            nonlocal lyric_color
            c = color_provider.current()
            if c is None:
                return False
            changed = c.lyric is not None and c.lyric != lyric_color
            if c.lyric is not None:
                lyric_color = c.lyric
                color_holder['lyric'] = c.lyric
            if c.card_bg is not None:
                color_holder['card_bg'] = c.card_bg
            if c.card_fg is not None:
                color_holder['card_fg'] = c.card_fg
            return changed

        def _start_bg_fetch(artist, title):
            """Kick the on-the-fly lyric fetch onto a daemon thread.

            The network round-trip (LRCLIB + fallbacks) can take several seconds;
            running it inline froze the display and swallowed track switches, so
            it runs off-thread and the loop polls ``holder['done']`` instead.
            """
            holder = {'done': False, 'lrc': None}

            def work():
                try:
                    holder['lrc'] = fetch_lyrics_on_the_fly(
                        artist, title, lrc_dir, is_wlrc=is_wlrc)
                except Exception:
                    holder['lrc'] = None
                finally:
                    holder['done'] = True

            threading.Thread(target=work, daemon=True).start()
            return holder

        def _hud(paint, seconds=1.6):
            nonlocal hud_until, hud_paint
            hud_paint, hud_until = paint, time.monotonic() + seconds

        def _tick_hud():
            """Keep the bottom-row overlay up, then clear it once it expires.

            It sits outside the frame diff, so it is repainted every tick while
            up: a lyric repaint underneath would otherwise scrub it.
            """
            nonlocal hud_until
            if not hud_until:
                return
            if time.monotonic() > hud_until:
                clear_sync_hud()
                hud_until = 0.0
            else:
                hud_paint()

        def _handle_keys():
            """Act on every waiting keypress. Works on all screens."""
            nonlocal user_nudge, lead, effect, notes, context
            while True:
                key = key_reader.get()
                if not key:
                    return
                if key in '+=.-_,0':
                    if key == '0':
                        user_nudge = 0.0
                    else:
                        step = NUDGE_STEP if key in '+=.' else -NUDGE_STEP
                        user_nudge = max(-5.0, min(5.0, round(user_nudge + step, 3)))
                    lead = base_lead + user_nudge
                    _save_offset(user_nudge)
                    _hud(lambda: flash_sync(lead, lyric_color))
                elif key in 'qQ':
                    sync_data.running = False
                elif key in 'rR':
                    names = [n for n in REVEALS if not (is_wlrc and n in ('typewriter', 'karaoke'))]
                    effect = names[(names.index(effect) + 1) % len(names)] if effect in names else names[0]
                    _hud(lambda: flash_message(f' reveal: {effect}', lyric_color))
                elif key in 'nN':
                    notes = not notes
                    _hud(lambda: flash_message(f' notes {"on" if notes else "off"}', lyric_color))
                elif key in 'xX':
                    context = not context
                    _hud(lambda: flash_message(
                        f' surrounding lines {"on" if context else "off"}', lyric_color))
                elif key in 'cC':
                    _save_card()
                elif key in '?hH':
                    _hud(lambda: flash_message(KEY_HELP, lyric_color), 5.0)

        def _save_card():
            from .card import save_card
            text = shown_text.strip()
            if not text or not last_track:
                _hud(lambda: flash_message(' no lyric on screen to save', lyric_color))
                return
            try:
                path = save_card(text, last_track[0], last_track[1], font_data,
                                 bg=color_holder['card_bg'], accent=lyric_color)
                message = f' saved {path}'.replace(str(Path.home()), '~')
            except OSError as e:
                message = f' could not save the card: {e.strerror or e}'
            _hud(lambda: flash_message(message, lyric_color), 3.0)

        def _track_changed():
            """True once the player has moved off the shown track (or to an ad).

            Also the heartbeat of every waiting loop, so keys and the overlay
            stay live there too.
            """
            _handle_keys()
            _tick_hud()
            snap = sync_data.latest
            if snap is None:
                return False
            return is_ad(snap) or bool(snap.title and _is_other_track(snap, *last_track))

        def _hold_banner():
            """Keep the settled title card up for its full window.

            Returns False if the user skips to another track mid-hold (so the
            outer loop re-announces), True once the hold elapses. Recolours the
            card via the lyric accent if the cover lands while it's up.
            """
            while time.monotonic() < steady_until and sync_data.running:
                if _track_changed():
                    return False
                _sync_colors()
                time.sleep(0.05)
            return True

        def _searching(title):
            """Wait (responsively) for the background fetch.

            Holds the title card until ``steady_until``, then animates a spinner.
            Returns 'fetched' when the fetch lands, 'changed' on a track switch,
            or 'stop' when shutting down — so the loop never blocks on the
            network or freezes on the card.
            """
            nonlocal idle_phase
            while sync_data.running:
                if _track_changed():
                    return 'changed'
                if fetch_holder is not None and fetch_holder['done']:
                    return 'fetched'
                _sync_colors()
                if time.monotonic() >= steady_until:  # card hold done → animate
                    display_searching(title, _notes_now(), lyric_color, idle_phase)
                    idle_phase += 1
                time.sleep(0.1)
            return 'stop'

        def _idle_no_lyrics(title):
            """Drift the 'no synced lyrics' screen until the track changes.

            Replaces freezing on the title card forever when a song has no
            lyrics — the loop stays alive and re-announces the next track.
            """
            nonlocal idle_phase
            while sync_data.running:
                if _track_changed():
                    return
                _sync_colors()
                display_no_lyrics(title, _notes_now(), lyric_color)
                idle_phase += 1
                time.sleep(0.12)

        while sync_data.running:
            _handle_keys()
            _tick_hud()
            shown_text = ''
            state = get_state()
            if state is None:
                # No active player — gently animate a waiting screen.
                display_waiting(_notes_now(), idle_phase)
                idle_phase += 1
                last_track = None
                sync_data.current_title = None
                lyric_color = None
                fetch_holder = None
                time.sleep(0.2)
                continue

            # Spotify ad break → animated bored screen, no lyric lookup. Reset the
            # title so the real track re-announces with its glitch when it ends.
            if is_ad(state):
                display_ad(font_data, idle_phase, _notes_now())
                idle_phase += 1
                last_track = None
                sync_data.current_title = None
                lyric_color = None
                fetch_holder = None
                time.sleep(0.2)
                continue

            artist, title = state.artist or '', state.title

            # New track → announce it with a glitch burst. The album-cover colour
            # resolves off-thread (the download never blocks the announce); the
            # card reveals in whatever colour has landed, and a soft accent of it
            # tints the lyrics. ``steady_until`` is set *after* the glitch settles,
            # so the clean card is guaranteed visible for the full hold no matter
            # how slow the cover/lyric lookups are.
            if (artist, title) != last_track:
                last_track = (artist, title)
                sync_data.current_title = None
                fetch_holder = None
                lyric_color = None
                color_holder['card_bg'] = color_holder['card_fg'] = color_holder['lyric'] = None
                color_provider.on_track(get_art_url() if cover_color else None)
                _sync_colors()  # continuous sources (theme files) land instantly
                display_now_playing_glitch(artist, title, font_data)
                display_now_playing(
                    artist, title, font_data,
                    bg=color_holder['card_bg'],
                    fg=color_holder['card_fg'],
                )
                steady_until = time.monotonic() + BANNER_HOLD

            # Resolve lyrics. Local/derived first (instant); only the network
            # round-trip runs off-thread so the loop never blocks on it.
            lines = load_lines(artist, title, lrc_dir, is_wlrc)
            if lines is None:
                if fetch_holder is None:   # (cleared on every track change)
                    fetch_holder = _start_bg_fetch(artist, title)
                outcome = _searching(title)
                if outcome != 'fetched':
                    continue  # track changed or shutting down → re-loop
                lines = load_lines(artist, title, lrc_dir, is_wlrc, fetched=fetch_holder['lrc'])

            if lines is None:
                # Fetch finished but found nothing → hold the card, then idle
                # gracefully instead of freezing on the title forever.
                if not _hold_banner():
                    continue
                _idle_no_lyrics(title)
                continue

            # Hold the settled card for its full window (skip if the user moves on).
            if not _hold_banner():
                continue

            # Anchor the clock to a fresh, precise sample for the first line.
            state = get_state()
            if state is None or _is_other_track(state, artist, title):
                continue
            sync_data.current_artist = artist
            sync_data.current_title = title
            _anchor_clock(state)
            last_consumed = state.sampled_at   # newest sample folded into the clock
            sync_data.should_resync = False
            last_text = None
            last_tq = None
            last_idx = None                     # for reveal-effect line timing
            line_shown_at = time.monotonic()
            edges = [0.0]                       # word timing of the visible line

            while sync_data.running:
                _handle_keys()
                typewriter = effect == 'typewriter'
                karaoke = effect == 'karaoke'

                # Big events (track change / pause / seek) flagged by the monitor
                # → jump the clock straight onto a fresh sample.
                if sync_data.should_resync:
                    sync_data.should_resync = False
                    snap = sync_data.latest
                    if snap is not None and _is_other_track(snap, artist, title):
                        break  # new song → outer loop reloads + re-announces
                    if snap is not None:
                        _anchor_clock(snap)
                        last_consumed = snap.sampled_at

                # Continuous fine correction: ease the clock toward each fresh
                # player sample so a noisy initial anchor can't leave the whole
                # song running early or late. Also self-heals a pause/resume the
                # monitor's flag happened to miss.
                snap = sync_data.latest
                if (snap is not None and not _is_other_track(snap, artist, title)
                        and snap.sampled_at != last_consumed):
                    last_consumed = snap.sampled_at
                    if snap.status == 'Paused':
                        if not clock.paused:
                            clock.pause(snap.position, quantum=sync_data.quantum)
                            sync_data.paused = True
                    elif clock.paused:
                        _anchor_clock(snap)          # resumed
                    else:
                        clock.correct(snap.position, snap.sampled_at,
                                      quantum=sync_data.quantum)

                # Current playback estimate. ``current_pos`` carries the lead for
                # line selection; typewriter reveal tracks the raw position so a
                # phrase isn't cut off before it finishes typing.
                play = clock.position()
                current_pos = play + lead
                line_pos = play if typewriter else current_pos

                # Pick the line for now — recomputed each frame so a gentle
                # correction that nudges us back across a boundary is honoured,
                # not just forward motion.
                idx = _index_for(lines, line_pos)
                # Never step back a line for a sliver of clock correction: a
                # few frames of the previous line reads as a flicker. A real
                # seek backwards moves further than this and still goes through.
                if (last_idx is not None and 0 <= idx < last_idx
                        and line_pos > lines[last_idx][0] - BACKSTEP_TOLERANCE):
                    idx = last_idx

                text = '' if idx < 0 else lines[idx][1]

                # Note when the visible line changes — the reveal effects (fade /
                # glow) time their animation from this instant.
                if idx != last_idx:
                    last_idx = idx
                    line_shown_at = time.monotonic()
                    line_end = lines[idx + 1][0] if 0 <= idx + 1 < len(lines) else None
                    if idx >= 0:
                        start = lines[idx][0]
                        words = lines[idx].words if hasattr(lines[idx], 'words') else ()
                        edges = word_edges(text.split(), start,
                                           start + 5.0 if line_end is None else line_end, words)
                shown_text = text

                # Typewriter: progressively reveal the line character-by-character.
                # Uses line_pos (raw playback position without the lyric lead) so
                # the reveal tracks the actual vocal exactly.
                tw_display = text
                if typewriter and text and idx >= 0:
                    line_start = lines[idx][0]
                    line_end = (lines[idx + 1][0]
                                if idx + 1 < len(lines)
                                else line_start + 5.0)
                    tw_span = max(0.01, line_end - line_start)
                    tw_progress = min(1.0, max(0.0,
                                               (line_pos - line_start) / tw_span))
                    chars_to_show = min(len(text),
                                        int(len(text) * tw_progress + 0.5))
                    # Solid cursor when paused (frozen); blink at 3 Hz while playing.
                    if sync_data.paused:
                        tw_cursor = '▌'
                    else:
                        tw_cursor = '▌' if int(time.monotonic() * 3) % 2 == 0 else ' '
                    if chars_to_show < len(text):
                        tw_display = text[:chars_to_show] + tw_cursor
                    else:
                        tw_display = text

                # Recompose only when the line or the note layer actually
                # changes — the notes tick on a quantised clock so we don't
                # rebuild (or repaint) the frame every spin.
                note_positions = None
                tq = None
                if notes:
                    tq = int(time.monotonic() / NOTE_DT)
                # Pick up colours the moment they change — the album-art fetch
                # landing, or a live desktop-theme switch under our feet.
                if _sync_colors():
                    last_text = None  # force a repaint in the new colour

                # Premium reveal effect: recolour the line as it fades in / glows.
                # 'standard'/'typewriter' leave the colour untouched (eff == base)
                # and never keep the frame animating.
                elapsed = time.monotonic() - line_shown_at
                eff_color = line_effect_color(lyric_color, effect, elapsed, sync_data.paused)
                animating = effect_animating(effect, elapsed)

                # Karaoke: how many words have been sung. Rounded so the frame is
                # rebuilt only when the sweep moves by a visible step.
                sung = None
                if karaoke and text:
                    sung = round(progress(edges, line_pos), 2)

                # In typewriter mode the visible portion changes every tick, so we
                # compare the display string rather than the source text; while an
                # effect animates we repaint every frame so the colour keeps moving.
                cmp_text = (tw_display if typewriter else text, sung, context, effect)
                if cmp_text != last_text or tq != last_tq or animating:
                    last_text, last_tq = cmp_text, tq
                    if notes:
                        cols, rows = get_terminal_size()
                        note_positions = note_field.positions(cols, rows, tq * NOTE_DT)
                    around = (lines[idx - 1][1] if idx > 0 else '',
                              lines[idx + 1][1] if idx + 1 < len(lines) else '')
                    display_lyrics(tw_display, font_data=font_data, notes=note_positions,
                                   color=eff_color, words_sung=sung,
                                   context=around if context else None)

                _tick_hud()

                # Spin slower while paused — nothing advances, so save CPU.
                # In typewriter mode keep a snappy tick even when paused so the
                # UI stays responsive to resume/seek.
                if sync_data.paused:
                    time.sleep(refresh_rate if typewriter or hud_until else 0.2)
                else:
                    time.sleep(refresh_rate)

    except KeyboardInterrupt:
        pass
    finally:
        sync_data.running = False
        for sig, handler in old_handlers.items():
            signal.signal(sig, handler)
        key_reader.__exit__(None, None, None)
        clear_screen()
        show_cursor()
        leave_screen()
