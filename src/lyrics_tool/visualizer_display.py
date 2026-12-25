"""
Display utilities for LRC visualizer
Handles rendering text in various styles to terminal
"""
import sys
import os
import re
import time
import random
from typing import List, NamedTuple, Optional, Tuple

from . import cells
from .cells import PAD

RGB = Tuple[int, int, int]
_RESET = '\033[0m'

# Lyrics and track metadata come from the network (LRCLIB / syncedlyrics) and
# the media player, so they're untrusted. Strip C0/C1 control bytes — crucially
# the ESC (0x1b) that begins every ANSI sequence — before any of it reaches the
# terminal, so a crafted lyric or title can't inject cursor moves, colour, or
# screen-clearing escapes. Tab and newline are preserved.
_CTRL_RE = re.compile(r'[\x00-\x08\x0b-\x1f\x7f-\x9f]')


def sanitize_text(text: str) -> str:
    """Remove terminal control characters from externally-sourced text."""
    return _CTRL_RE.sub('', text) if text else text


def _one_line(text: str) -> str:
    """Sanitized ``text`` that is safe to place on a single frame row."""
    return sanitize_text(text or '').replace('\n', ' ').replace('\t', ' ')


# Dim, neutral grey for the ambient notes so they read as background, never
# competing with the lyric. 256-colour code keeps it terminal-friendly. A note
# may carry its own grey shade (depth/twinkle); this is the fallback.
_NOTE_GREY = 240
_NOTE_SGR = f'\033[38;5;{_NOTE_GREY}m'


def _note_sgr(shade: int) -> str:
    """SGR for a note painted in 256-colour grey ``shade`` (dim → soft)."""
    return f'\033[38;5;{shade}m'

# Glyphs the track-switch glitch burst scrambles letters into. A mix of block
# shading + symbols reads as digital corruption without breaking column width.
_GLITCH_GLYPHS = '▓▒░█▌▐#@%&$*!?/\\|=+<>'

# Braille spinner cycled by the waiting / searching screens. Every glyph is a
# single cell wide, so the centered frame never shifts as it spins.
_SPINNER = '⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏'

# Bored faces the ad-break screen cycles through (held a few ticks each), with a
# drifting snooze trail beside them — turns a static card into a little "waiting
# it out" loop. All glyphs are narrow BMP characters so column width is stable.
_AD_FACES = ['( -_- )', '( ¬_¬ )', '( ˘_˘ )', '( =_= )', '( ·_· )']
_AD_SNOOZE = ['z   ', 'zZ  ', 'zZz ', ' zZz', '  zZ', '   z']


# Diff-render state: skip redraws when the frame is unchanged, and cache
# expensive block-letter renders keyed by (text, terminal-size).
_render_cache = {}
_RENDER_CACHE_MAX = 512
_last_frame = None
_last_size = None


def _real_size() -> tuple:
    try:
        s = os.get_terminal_size()
        return s.columns, s.lines
    except Exception:
        return 80, 24


def get_terminal_size() -> tuple:
    """Current terminal size as ``(columns, rows)``."""
    return _real_size()


def clear_screen():
    """Clear the terminal screen (and reset any lingering colour)."""
    global _last_frame
    sys.stdout.write(_RESET + '\033[2J\033[H')
    sys.stdout.flush()
    _last_frame = None


def hide_cursor():
    """Hide terminal cursor"""
    sys.stdout.write('\033[?25l')
    sys.stdout.flush()


def show_cursor():
    """Show terminal cursor"""
    sys.stdout.write('\033[?25h')
    sys.stdout.flush()


def enter_screen():
    """Switch to the alternate screen, leaving the shell's scrollback untouched."""
    sys.stdout.write('\033[?1049h')
    sys.stdout.flush()


def leave_screen():
    """Return to the normal screen exactly as it was."""
    sys.stdout.write(_RESET + '\033[?1049l')
    sys.stdout.flush()


def flash_message(label: str, color: Optional[RGB] = None):
    """Overlay ``label`` on the bottom row, outside the frame diff-renderer.

    Uses a save/restore-cursor pair, so it neither forces a full repaint nor
    corrupts ``_last_frame``. Cleared by :func:`clear_sync_hud`.
    """
    cols, rows = _real_size()
    label = cells.widen(sanitize_text(label))
    label = cells.fit(label, min(cells.width(label), max(0, cols - 1))).replace(PAD, '')
    sgr = f'\033[38;2;{color[0]};{color[1]};{color[2]}m' if color is not None else ''
    # Save cursor, jump to bottom-left, clear the line, paint, restore.
    sys.stdout.write(f'\0337\033[{rows};1H\033[2K{sgr}{label}{_RESET}\0338')
    sys.stdout.flush()


def flash_sync(offset: float, color: Optional[RGB] = None):
    """Briefly show the live sync offset on the bottom row.

    ``offset`` is the net lead in seconds: positive = lyrics shown earlier than
    the player, negative = later.
    """
    sign = '+' if offset >= 0 else '-'
    when = 'earlier' if offset > 0 else ('later' if offset < 0 else 'in step')
    flash_message(f' sync {sign}{abs(offset):.2f}s · {when}   [-]/[+] adjust  [0] reset ', color)


def clear_sync_hud():
    """Erase the bottom-row sync overlay left by :func:`flash_sync`."""
    global _last_frame
    _, rows = _real_size()
    sys.stdout.write(f'\0337\033[{rows};1H\033[2K\0338')
    sys.stdout.flush()
    _last_frame = None   # the overlay ate the frame's last row; repaint it


def _as_fonts(font) -> list:
    """Normalise a Font or a Font ladder (or None) to a list of fonts."""
    if font is None:
        return []
    return font if isinstance(font, list) else [font]


def _primary_font(font):
    """The largest / preferred font from a single Font or a ladder."""
    fonts = _as_fonts(font)
    return fonts[0] if fonts else None


def _place_block(block_lines: List[str], cols: int, rows: int) -> Tuple[str, int, List[int]]:
    """Center lines in a cols x rows frame: ``(frame, top row, left column per line)``."""
    block_lines = block_lines[:rows]
    pad_top = max(0, (rows - len(block_lines)) // 2)
    lefts = [max(0, (cols - cells.width(line)) // 2) for line in block_lines]
    blank = ' ' * cols
    output = [blank] * pad_top
    output += [cells.fit(' ' * left + line, cols) for left, line in zip(lefts, block_lines)]
    output += [blank] * (rows - len(output))
    return '\n'.join(output), pad_top, lefts


def _center_block(block_lines: List[str], cols: int, rows: int) -> str:
    """Vertically + horizontally center pre-rendered lines into a cols x rows frame."""
    return _place_block(block_lines, cols, rows)[0]


def _pack_words(words: List[str], font, cols: int) -> List[List[str]]:
    """Greedily pack words into rows whose rendered width fits ``cols``."""
    row_words: List[List[str]] = []
    current: List[str] = []
    for word in words:
        trial = current + [word]
        trial_w = max((len(l) for l in font.render_row(trial)), default=0)
        if current and trial_w > cols:
            row_words.append(current)
            current = [word]
        else:
            current = trial
    if current:
        row_words.append(current)
    return row_words


def _pack_block_lines(text: str, font, cols: int) -> tuple:
    """Render text into stacked art rows that fit ``cols`` wide, for a Font.

    Returns (block_lines, max_width). Words are greedily packed into rows and
    rows stacked with a blank separator between them.
    """
    block_lines: List[str] = []
    for idx, rw in enumerate(_pack_words(font.prep(text).split() or [''], font, cols)):
        if idx > 0:
            block_lines.append('')
        block_lines.extend(font.render_row(rw))
    max_width = max((len(l) for l in block_lines), default=0)
    return block_lines, max_width


class Layout(NamedTuple):
    """A line laid out on screen: the frame, and where each word landed.

    ``words`` holds, per word, its ``(first row, row count, start col, end col)``
    boxes. There is one box, or several when a long word had to be broken.
    """

    frame: str
    words: List[List[Tuple[int, int, int, int]]]


def _fits(text: str, f, cols: int, rows: int):
    """``text`` packed in art font ``f``, or None when it can't be drawn there."""
    if not f.covers(text) or not f.prep(text).strip():
        return None   # wrong script for these glyphs, or nothing but symbols
    block_lines, max_width = _pack_block_lines(text, f, cols)
    if max_width > cols or len(block_lines) > rows:
        return None
    return block_lines


def layout_text(text: str, font) -> Layout:
    """Lay ``text`` out as art letters, adapting to the terminal size.

    ``font`` is a single Font or a largest-first **ladder** of Fonts (as
    ``get_font('auto')`` returns). Each candidate is wrapped across rows to fit
    the width; the first that also fits the height wins, so a long line in a
    narrow panel steps down to a more compact font. Text no art font can draw,
    whether for lack of room or of glyphs (Korean, Arabic, Greek, ...), is set
    in the terminal's own font instead.
    """
    text = sanitize_text(text)
    cols, rows = get_terminal_size()
    fonts = [f for f in _as_fonts(font) if f.name != 'plain']

    key = ('art', tuple(getattr(f, 'name', '?') for f in fonts), text, cols, rows)
    cached = _render_cache.get(key)
    if cached is not None:
        return cached

    boxes: List[List[Tuple[int, int, int, int]]] = []
    for f in fonts:
        block_lines = _fits(text, f, cols, rows)
        if block_lines is None:
            continue
        frame, top, lefts = _place_block(block_lines, cols, rows)
        at = 0
        for rw in _pack_words(f.prep(text).split(), f, cols):
            left = lefts[at]
            for start, end in f.word_spans(rw):
                boxes.append([(top + at, f.height, left + start, left + end)])
            at += f.height + 1
        break
    else:
        wrapped, places = cells.wrap_words(text, cols)
        frame, top, lefts = _place_block(wrapped, cols, rows)
        for place in places:
            boxes.append([(top + ln, 1, lefts[ln] + a, lefts[ln] + b)
                          for ln, a, b in place if ln < len(lefts)])

    result = Layout(frame, boxes)
    if len(_render_cache) >= _RENDER_CACHE_MAX:
        _render_cache.clear()
    _render_cache[key] = result
    return result


def render_block_text(text: str, font) -> str:
    """The frame of :func:`layout_text`, for callers that don't need word places."""
    return layout_text(text, font).frame


# Right-to-left scripts: the terminal reorders and joins their letters, so a
# colour change inside a word would break its shape. They light up word by word.
_RTL_RE = re.compile('[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufefc]')


def sung_columns(layout: Layout, words_sung: float, text: str = '') -> dict:
    """``{row: column}``: every cell left of ``column`` on ``row`` has been sung."""
    bounds: dict = {}
    whole = int(words_sung)
    part = words_sung - whole
    if part and _RTL_RE.search(text):
        whole, part = whole + 1, 0.0
    for boxes in layout.words[:whole]:
        for row, height, _, end in boxes:
            for r in range(row, row + height):
                bounds[r] = max(bounds.get(r, 0), end)
    if part and whole < len(layout.words):
        boxes = layout.words[whole]
        left = part * sum(end - start for _, _, start, end in boxes)
        for row, height, start, end in boxes:
            if left <= 0:
                break
            stop = start + int(round(min(left, end - start)))
            left -= end - start
            for r in range(row, row + height):
                bounds[r] = max(bounds.get(r, 0), stop)
    return bounds


def render_sample(font, text: str, cols: int) -> List[str]:
    """Left-aligned art rows for a font preview (no vertical centering).

    Uses the primary font of a ladder, packs ``text`` to ``cols`` and returns the
    raw rows so the caller can print them under a heading.
    """
    f = _primary_font(font)
    if f is None:
        return [text]
    block_lines, _ = _pack_block_lines(sanitize_text(text), f, cols)
    return block_lines or [text]


def render_now_playing(artist: str, title: str, font_data: dict) -> str:
    """Render a full-screen 'now playing' card: title in block letters with the
    artist on a plain centered line beneath it."""
    artist, title = _one_line(artist), _one_line(title)
    cols, rows = get_terminal_size()

    block_lines = None
    for f in _as_fonts(font_data):
        block_lines = _fits(title, f, cols, rows - 2)
        if block_lines is not None:
            break
    if block_lines is None:
        block_lines = cells.wrap(title.upper(), cols)

    artist_line = cells.widen(artist.strip())
    if artist_line:
        block_lines = block_lines + ['', cells.fit(artist_line, min(cols, cells.width(artist_line)))]

    return _center_block(block_lines, cols, rows)


def _tint_frame(frame: str, bg: RGB, fg: RGB) -> str:
    """Paint every row of a frame on a solid ``bg`` with ``fg`` text.

    Each row is already padded to the full width, so wrapping it in a
    background-colour SGR fills the whole screen with the cover's colour.
    """
    br, bgc, bb = bg
    fr, fgc, fb = fg
    sgr = f'\033[48;2;{br};{bgc};{bb}m\033[38;2;{fr};{fgc};{fb}m'
    return '\n'.join(f'{sgr}{row}{_RESET}' for row in frame.split('\n'))


def _overlay_notes(frame: str, notes: List[Tuple[int, int, str]]) -> str:
    """Stamp dim music-note glyphs onto the blank cells of ``frame``.

    Notes are only placed on spaces, so they drift *behind* the lyric letters
    and never obscure them. Each glyph is wrapped in colour codes but stays one
    cell wide, keeping the frame's column alignment intact.
    """
    if not notes:
        return frame
    grid = [cells.columns(row) for row in frame.split('\n')]
    for note in notes:
        row, col, glyph = note[0], note[1], note[2]
        shade = note[3] if len(note) > 3 else _NOTE_GREY
        if 0 <= row < len(grid) and 0 <= col < len(grid[row]) and grid[row][col] == ' ':
            grid[row][col] = f'{_note_sgr(shade)}{glyph}{_RESET}'
    return '\n'.join(''.join(row) for row in grid)


def _jitter_color(rgb: RGB, amount: float) -> RGB:
    """Randomly nudge each channel by up to ``amount`` for a chromatic flicker."""
    j = int(40 * amount)
    if j <= 0:
        return rgb
    return tuple(max(0, min(255, c + random.randint(-j, j))) for c in rgb)


# Hot flicker colours the glitch flashes between for a chromatic-aberration feel.
_GLITCH_HOT = [(255, 40, 90), (40, 220, 255), (255, 255, 255), (180, 60, 255)]


def _glitch_frame(frame: str, cols: int, amount: float) -> str:
    """Corrupt a frame for the track-switch glitch burst.

    ``amount`` (1→0) scales how violent the corruption is. Three layered effects:
    horizontal *band tears* (contiguous row groups slip sideways), per-letter
    *scramble* into :data:`_GLITCH_GLYPHS`, and occasional whole-row *dropouts*.
    Every row is re-padded to exactly ``cols`` so the tint/overwrite stays aligned.
    """
    lines = frame.split('\n')
    n = len(lines)

    # Band tears: shift a few contiguous bands of rows by a chunky offset.
    for _ in range(int(amount * 3) + 1):
        if random.random() >= amount:
            continue
        h = random.randint(1, max(1, n // 4))
        top = random.randint(0, max(0, n - h))
        shift = random.randint(-10, 10)
        for i in range(top, top + h):
            ln = lines[i]
            if shift > 0:
                ln = ' ' * shift + ln
            elif shift < 0:
                ln = ln[-shift:]
            lines[i] = ln

    out: List[str] = []
    for line in lines:
        if line.strip():
            if random.random() < amount * 0.12:        # whole-row dropout
                line = ''
            else:                                       # per-letter scramble
                chars = list(line)
                for i, c in enumerate(chars):
                    if c in (' ', PAD) or (i + 1 < len(chars) and chars[i + 1] == PAD):
                        continue   # scrambling half a wide glyph would shift the row
                    if random.random() < amount * 0.32:
                        chars[i] = random.choice(_GLITCH_GLYPHS)
                line = ''.join(chars)
        out.append(cells.fit(line, cols))
    return '\n'.join(out)


def _glitch_tint(frame: str, bg: Optional[RGB], fg: Optional[RGB], amount: float) -> str:
    """Colour a corrupted glitch frame, flickering rows toward hot accent colours.

    With a cover (``bg``/``fg`` set) each row is filled with the tinted background
    and its text either jittered ``fg`` or, with probability scaling on
    ``amount``, a hot flicker colour. Without a cover the text alone flickers on
    the default background.
    """
    out: List[str] = []
    for row in frame.split('\n'):
        if random.random() < amount * 0.45:
            fr, fgc, fb = random.choice(_GLITCH_HOT)
        elif fg is not None:
            fr, fgc, fb = _jitter_color(fg, amount)
        else:
            out.append(row)                            # no cover, no flicker: plain
            continue
        fg_sgr = f'\033[38;2;{fr};{fgc};{fb}m'
        if bg is not None:
            br, bgc, bb = _jitter_color(bg, amount * 0.5)
            out.append(f'\033[48;2;{br};{bgc};{bb}m{fg_sgr}{row}{_RESET}')
        else:
            out.append(f'{fg_sgr}{row}{_RESET}')
    return '\n'.join(out)


def _mix(a: RGB, b: RGB, t: float) -> RGB:
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))


# How far ahead-of-voice words fade toward black, and the glow on the sweep's
# leading edge (cells, share of white).
_UNSUNG = 0.62
_EDGE_CELLS = 2
_EDGE_GLOW = 0.6


def _compose_lyric(frame: str, notes, color: Optional[RGB], sung: Optional[dict] = None,
                   shades: Optional[dict] = None) -> str:
    """Paint a lyric frame: letters in ``color``, notes dim grey, spaces blank.

    Does notes and text-colour in a single pass over the plain frame so neither
    fights the other's escape codes: note glyphs only ever land on space cells,
    and the colour run is closed before/after them. Visible column width is
    preserved (each glyph/letter stays in its own cell).

    ``sung`` (see :func:`sung_columns`) turns on the karaoke sweep: cells left of
    the row's bound take the full colour, the rest a dimmed one. ``shades`` maps
    a row to a 256-colour grey, for context lines that sit behind the lyric.
    """
    note_map = {}
    for note in notes or ():
        note_map[(note[0], note[1])] = (note[2], note[3] if len(note) > 3 else _NOTE_GREY)

    def sgr(rgb: RGB) -> str:
        return f'\033[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m'

    base = lit = dim = edge = None
    if sung is not None:
        accent = color or (230, 230, 230)
        lit, dim = sgr(accent), sgr(_mix(accent, (0, 0, 0), _UNSUNG))
        edge = sgr(_mix(accent, (255, 255, 255), _EDGE_GLOW))
    elif color is not None:
        base = sgr(color)

    out_lines: List[str] = []
    for ri, row in enumerate(frame.split('\n')):
        parts: List[str] = []
        active = None
        shade = _note_sgr(shades[ri]) if shades and ri in shades else None
        bound = sung.get(ri, 0) if sung is not None else 0
        for ci, ch in enumerate(cells.columns(row)):
            note = note_map.get((ri, ci)) if ch == ' ' and note_map else None
            if note is not None:
                want = None
                ch = f'{_note_sgr(note[1])}{note[0]}{_RESET}'
            elif ch in (' ', ''):
                want = active if ch == '' else None
            elif shade is not None:
                want = shade
            elif sung is None:
                want = base
            elif ci >= bound:
                want = dim
            else:
                want = edge if ci >= bound - _EDGE_CELLS else lit
            if want != active:
                if active is not None:
                    parts.append(_RESET)
                if want is not None:
                    parts.append(want)
                active = want
            parts.append(ch)
        if active is not None:
            parts.append(_RESET)
        out_lines.append(''.join(parts))
    return '\n'.join(out_lines)


def _render_status(lines: List[str], notes=None, color: Optional[RGB] = None) -> str:
    """Center a stack of plain text lines into the terminal, with notes/colour.

    Shared by the ambient idle screens (waiting, searching, no-lyrics): each is
    just a few centered lines drifting over the same music notes as the lyrics,
    so the view never goes dead while we wait on the player or the network.
    """
    cols, rows = get_terminal_size()
    frame = _center_block([cells.widen(_one_line(line)) for line in lines], cols, rows)
    if notes or color is not None:
        frame = _compose_lyric(frame, notes, color)
    return frame


def render_simple_text(text: str, centered: bool = True) -> str:
    """
    Render text in simple format (no block letters).
    
    Args:
        text: Text to render
        centered: Whether to center the text
        
    Returns:
        Rendered text as string
    """
    text = sanitize_text(text)
    cols, rows = get_terminal_size()

    if centered:
        return _center_block(cells.wrap(text, cols), cols, rows)
    else:
        return text


def render_waiting() -> str:
    """
    Render waiting/loading indicator.

    Returns:
        Rendered waiting text
    """
    return render_simple_text("•••", centered=True)


def display_searching(
    title: str,
    notes=None,
    color: Optional[RGB] = None,
    phase: int = 0,
):
    """Animated 'finding lyrics' screen shown while a track's lyrics download.

    A braille spinner over the song title, drifting on the ambient notes — keeps
    the view alive (and responsive to track switches) instead of freezing on the
    title card while the network call runs off-thread.
    """
    spin = _SPINNER[phase % len(_SPINNER)]
    lines = ['', f'{spin}  finding lyrics  {spin}', '', (title or '').strip(), '']
    _paint(_render_status(lines, notes, color), clear=False)


def display_no_lyrics(
    title: str,
    notes=None,
    color: Optional[RGB] = None,
):
    """Graceful idle screen for a track we couldn't find synced lyrics for.

    Replaces the old behaviour of freezing on the title card forever: the notes
    keep drifting and the loop keeps watching for the next track, so the app
    never *looks* stuck just because one song has no lyrics.
    """
    lines = [
        '♪   ·   ♫   ·   ♩',
        '',
        'no synced lyrics for',
        (title or '').strip(),
        '',
        'still listening — switch track anytime',
    ]
    _paint(_render_status(lines, notes, color), clear=False)


def _paint(frame: str, clear: bool):
    """Write a full-screen frame, diffing against the last paint.

    Skips the write entirely when nothing changed (no flicker, no CPU). Repaints
    from the home position instead of clearing the whole screen, except on an
    explicit clear or a terminal resize, where a one-shot clear avoids artifacts.
    """
    global _last_frame, _last_size
    real_cols, real_rows = _real_size()
    resized = (real_cols, real_rows) != _last_size
    _last_size = (real_cols, real_rows)

    if frame == _last_frame and not clear and not resized:
        return

    # Lead every paint with a reset so a previous frame's colour (e.g. the
    # cover-tinted card) can never bleed into the next one (e.g. the lyrics).
    prefix = ('\033[2J\033[H' if (clear or resized) else '\033[H') + _RESET
    sys.stdout.write(prefix + frame.replace(PAD, ''))
    sys.stdout.flush()
    _last_frame = frame


def display_text(text: str, use_block_letters: bool = True, font_data: dict = None, clear: bool = False):
    """
    Display text in the terminal (diffed; only repaints on change/resize).

    Args:
        text: Text to display
        use_block_letters: Whether to use block letter rendering
        font_data: Font to use for block letters
        clear: Force a full clear before painting
    """
    if use_block_letters and font_data:
        frame = render_block_text(text, font_data)
    else:
        frame = render_simple_text(text)
    _paint(frame, clear)


def display_waiting(notes=None, phase: int = 0, clear: bool = False):
    """
    Display the 'waiting for a player' screen (animated spinner + notes).

    Args:
        notes: Iterable of (row, col, glyph) background notes, or None
        phase: Animation tick (advance once per call to spin the indicator)
        clear: Force a full clear before painting
    """
    spin = _SPINNER[phase % len(_SPINNER)]
    lines = [spin, '', 'waiting for a player', '', 'play something to begin']
    _paint(_render_status(lines, notes, None), clear)


def display_now_playing(
    artist: str,
    title: str,
    font_data: dict = None,
    bg: Optional[RGB] = None,
    fg: Optional[RGB] = None,
):
    """
    Display the now-playing card (track title + artist).

    Forces a full clear so the card cleanly replaces whatever lyrics were on
    screen for the previous track. When ``bg``/``fg`` are given (derived from
    the album cover), the whole card is tinted in that colour with readable
    text; otherwise it uses the default terminal colours.

    Args:
        artist: Artist name shown beneath the title
        title: Track title shown in block letters
        font_data: Font to use for block letters
        bg: Optional background RGB taken from the album cover
        fg: Optional foreground RGB (white on dark covers, dark on light ones)
    """
    frame = render_now_playing(artist, title, font_data)
    if bg is not None and fg is not None:
        frame = _tint_frame(frame, bg, fg)
    _paint(frame, clear=True)


def display_now_playing_glitch(
    artist: str,
    title: str,
    font_data: dict = None,
    bg: Optional[RGB] = None,
    fg: Optional[RGB] = None,
    frames: int = 8,
    frame_dt: float = 0.03,
):
    """Announce a track with a short glitch burst, then settle to the clean card.

    Paints ``frames`` decaying-corruption frames (band tears, letters scrambling,
    hot colour flicker) before resolving to the steady — optionally cover-tinted —
    now-playing card. Blocks for roughly ``frames * frame_dt`` seconds (~0.5s);
    the caller holds the settled card for the rest of its on-screen time.
    ``bg``/``fg`` tint exactly like :func:`display_now_playing`.
    """
    cols, _ = get_terminal_size()
    base = render_now_playing(artist, title, font_data)
    for k in range(frames):
        amount = 1.0 - (k / max(1, frames))      # 1 → ~0 over the burst
        g = _glitch_frame(base, cols, amount)
        g = _glitch_tint(g, bg, fg, amount)
        _paint(g, clear=(k == 0))                 # clear once, then repaint home
        time.sleep(frame_dt)
    frame = base
    if bg is not None and fg is not None:
        frame = _tint_frame(frame, bg, fg)
    _paint(frame, clear=False)


def render_ad_screen(font_data: dict = None, phase: int = 0) -> str:
    """Render the 'ad break' screen: 'AD' in block letters over a bored face.

    ``phase`` animates the card: the bored face changes every few ticks and a
    snooze trail (``z`` → ``zZz`` → drifting off) cycles beside it, so the wait
    reads as "dozing through the ad" rather than a frozen frame.
    """
    cols, rows = get_terminal_size()
    ad_font = _primary_font(font_data)
    if ad_font is not None:
        block, max_width = _pack_block_lines('AD', ad_font, cols)
        if max_width > cols or len(block) + 3 > rows:
            block = ['AD']
    else:
        block = ['AD']
    face = _AD_FACES[(phase // 4) % len(_AD_FACES)]
    snooze = _AD_SNOOZE[phase % len(_AD_SNOOZE)]
    lines = block + ['', f'{face}   {snooze}', '', 'ad break — back to the music soon']
    return _center_block(lines, cols, rows)


def display_ad(
    font_data: dict = None,
    phase: int = 0,
    notes=None,
    color: Optional[RGB] = None,
    clear: bool = False,
):
    """Show the animated bored 'ad break' screen while a Spotify advert plays.

    Advance ``phase`` once per call to animate the bored face and snooze trail;
    ``notes`` drift behind it just like on the lyric view.
    """
    frame = render_ad_screen(font_data, phase)
    if notes or color is not None:
        frame = _compose_lyric(frame, notes, color)
    _paint(frame, clear)


def _add_context(frame: str, before: str, after: str, cols: int) -> Tuple[str, dict]:
    """Set the neighbouring lines at the top and bottom, where there is room.

    They only ever take rows that are blank with a blank row toward the lyric,
    so a tall block-letter line simply crowds them out.
    """
    rows = frame.split('\n')
    shades: dict = {}

    def put(at: int, inner: int, text: str, grey: int):
        text = ' '.join(sanitize_text(text).split())
        if text and 0 <= inner < len(rows) and not rows[at].strip() and not rows[inner].strip():
            line = cells.widen(text)
            if cells.width(line) > cols - 4:
                line = cells.fit(line, max(1, cols - 5)).rstrip() + '\u2026'
            left = max(0, (cols - cells.width(line)) // 2)
            rows[at] = cells.fit(' ' * left + line, cols)
            shades[at] = grey

    if len(rows) >= 5:
        put(1, 2, before, 238)
        put(len(rows) - 2, len(rows) - 3, after, 243)
    return '\n'.join(rows), shades


def display_lyrics(
    text: str,
    font_data: dict = None,
    notes=None,
    color: Optional[RGB] = None,
    clear: bool = False,
    words_sung: Optional[float] = None,
    context: Optional[Tuple[str, str]] = None,
):
    """
    Display a lyric line with the ambient music notes drifting behind it.

    Args:
        text: Lyric line to display
        font_data: Font to use for block letters (plain centered text if None)
        notes: Iterable of (row, col, glyph) background notes, or None
        color: Optional RGB to paint the lyric letters in (e.g. the album
            cover's accent colour); notes stay dim grey regardless
        clear: Force a full clear before painting
        words_sung: Karaoke progress in words (2.5 = halfway through the third);
            None paints the whole line in one colour
        context: ``(previous, next)`` lines to set dimly above and below
    """
    layout = layout_text(text, font_data)
    frame, shades = layout.frame, None
    if context:
        frame, shades = _add_context(frame, context[0], context[1], get_terminal_size()[0])
    sung = sung_columns(layout, words_sung, text) if words_sung is not None else None
    if notes or color is not None or sung is not None or shades:
        frame = _compose_lyric(frame, notes, color, sung, shades)
    _paint(frame, clear)
