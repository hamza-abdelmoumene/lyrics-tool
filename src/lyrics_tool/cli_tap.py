"""
lyricsooo-tap — time a song's lyrics yourself, by tapping along.

Plenty of songs have their words online but nobody has synced them. Play the
song, press Space as each line starts, and the result is ready for ``lyricsooo``.
"""
import argparse
import sys
import time
from pathlib import Path
from typing import List, Optional

from . import __version__
from .paths import processed_dir

# How far before the undone line playback jumps back, to give a run-up to it.
RUN_UP = 2.5
# People press a beat after they hear it. Subtracted from every tap.
REACTION = 0.12


class TapSession:
    """The state of a sync in progress. Pure logic: no terminal, no player."""

    def __init__(self, texts: List[str], reaction: float = REACTION):
        self.texts = [' '.join(t.split()) for t in texts if t.strip()]
        self.times: List[float] = []
        self.reaction = reaction

    @property
    def index(self) -> int:
        """The line the next tap will time."""
        return len(self.times)

    @property
    def done(self) -> bool:
        return self.index >= len(self.texts)

    def tap(self, position: float) -> bool:
        """Start the next line at ``position``. False when none is left."""
        if self.done:
            return False
        at = max(0.0, position - self.reaction)
        # Lines run forward: a tap after scrubbing back can't reorder them.
        if self.times:
            at = max(at, self.times[-1] + 0.05)
        self.times.append(at)
        return True

    def undo(self) -> Optional[float]:
        """Forget the last tap; returns where to rewind to, or None."""
        if not self.times:
            return None
        return max(0.0, self.times.pop() - RUN_UP)

    def lines(self) -> List[dict]:
        return [{'timestamp': t, 'text': x} for t, x in zip(self.times, self.texts)]


def _screen(session: TapSession, title: str, position: float, playing: bool,
            cols: int, rows: int) -> str:
    from . import cells
    from .visualizer_display import _one_line

    bold, dim, green, reset = '\033[1m', '\033[2m', '\033[38;2;150;215;150m', '\033[0m'
    head = f'{int(position // 60)}:{position % 60:04.1f}  {"playing" if playing else "paused"}'

    def row(text, style=''):
        return style + cells.fit(cells.widen(_one_line(text)), cols - 1).replace(cells.PAD, '') + reset

    out = [row(f' {title}', bold), row(f' {head}   {session.index}/{len(session.texts)} lines', dim), '']
    room = max(3, rows - 6)
    first = max(0, min(session.index - room // 3, len(session.texts) - room))
    for i in range(first, first + room):
        if i >= len(session.texts):
            out.append(row(''))
        elif i < session.index:
            t = session.times[i]
            out.append(row(f'  {int(t // 60)}:{t % 60:05.2f}  {session.texts[i]}', green))
        elif i == session.index:
            out.append(row(f' ▸         {session.texts[i]}', bold))
        else:
            out.append(row(f'           {session.texts[i]}', dim))
    out.append('')
    keys = ('all lines timed: [s]ave  [b]ack  [q]uit' if session.done else
            '[space] this line starts now   [b]ack   [s]ave   [q]uit without saving')
    out.append(row(' ' + keys, dim))
    return '\n'.join(out[:rows])


def _run(session: TapSession, title: str, track) -> bool:
    """The interactive loop. True to save."""
    from . import visualizer_display as vd
    from .keyinput import KeyReader
    from .sync import PlaybackClock, QuantumDetector
    from .visualizer_player import get_state, seek

    clock, quantum, sampled = PlaybackClock(), QuantumDetector(), None
    vd.enter_screen()
    vd.hide_cursor()
    keys = KeyReader()
    keys.__enter__()
    try:
        while True:
            state = get_state()
            if state is not None and (state.artist or '', state.title) == track:
                playing = state.status == 'Playing'
                q = quantum.update(state.position)
                if sampled is None or playing == clock.paused:
                    clock.reset(state.position, state.sampled_at, playing, q)
                elif state.sampled_at != sampled and playing:
                    clock.correct(state.position, state.sampled_at, q)
                sampled = state.sampled_at
                here = True
            else:
                here = playing = False
            # Drain every key at its own instant, so quick taps aren't merged.
            key = keys.get()
            while key:
                if key in ' \n\r' and here:
                    session.tap(clock.position())
                elif key in 'b\x7f\x08':
                    back = session.undo()
                    if back is not None and seek(back):
                        clock.reset(back, None, playing)
                elif key == 's' and session.times:
                    return True
                elif key in 'q\x03':
                    return False
                key = keys.get()
            cols, rows = vd.get_terminal_size()
            label = title if here else f'{title}   (go back to this song to continue)'
            vd._paint(_screen(session, label, clock.position(), playing, cols, rows), clear=False)
            time.sleep(0.03)
    except KeyboardInterrupt:
        return False
    finally:
        keys.__exit__(None, None, None)
        vd.show_cursor()
        vd.leave_screen()


def main():
    parser = argparse.ArgumentParser(
        prog='lyricsooo-tap',
        description='Sync lyrics by tapping along: play the song, press Space as '
                    'each line starts. Finds the words online, or reads them from a file.',
    )
    parser.add_argument('--version', action='version', version=f'%(prog)s {__version__}')
    parser.add_argument('lyrics', type=Path, nargs='?', default=None,
                        help='Text file with one lyric line per row '
                             '(default: look the playing song up on LRCLIB)')
    parser.add_argument('--lrc-dir', type=Path, default=None,
                        help='Where to save (default: where lyricsooo reads from)')
    parser.add_argument('--player', type=str, default=None,
                        help='MPRIS player to follow (default: auto-detect)')
    parser.add_argument('--reaction', type=float, default=REACTION * 1000, metavar='MS',
                        help='Reaction time subtracted from each tap, in milliseconds '
                             f'(default: {REACTION * 1000:.0f})')
    args = parser.parse_args()

    from .keyinput import enable_ansi, stdin_is_tty
    from .parser import parse_lrc_text, read_lyrics_text
    from .puller import find_lyrics
    from .visualizer_main import store_lyrics
    from .visualizer_player import get_track_full, set_player

    enable_ansi()
    set_player(args.player)
    full = get_track_full()
    if full is None:
        print('Nothing is playing. Start the song you want to sync, then run this again.',
              file=sys.stderr)
        return 1
    artist, title, album, duration = full
    label = ' — '.join(x for x in (artist, title) if x)

    if args.lyrics:
        try:
            text = read_lyrics_text(args.lyrics)
        except OSError as e:
            print(f'Could not read {args.lyrics}: {e.strerror}', file=sys.stderr)
            return 1
    else:
        print(f'Looking up the words of {label}...')
        text = find_lyrics(artist, title, album, duration, synced=False)
        if not text:
            print('No lyrics found online. Put them in a text file, one line per row, and run:\n'
                  '  lyricsooo-tap words.txt', file=sys.stderr)
            return 1
    # An .lrc works too: re-time its words from scratch.
    timed = parse_lrc_text(text)
    session = TapSession([ln['text'] for ln in timed] if timed else text.splitlines(),
                         reaction=args.reaction / 1000)
    if not session.texts:
        print('That file has no lyric lines in it.', file=sys.stderr)
        return 1
    if not stdin_is_tty():
        print('lyricsooo-tap needs an interactive terminal.', file=sys.stderr)
        return 1

    if not _run(session, label, (artist, title)):
        print('Nothing saved.')
        return 0
    from .parser import format_line
    content = '\n'.join(format_line(ln) for ln in session.lines()) + '\n'
    path = store_lyrics(content, artist, title, args.lrc_dir or processed_dir(), split=False)
    if path is None:
        print('Could not save the lyrics.', file=sys.stderr)
        return 1
    print(f'Saved {len(session.times)} of {len(session.texts)} lines to {path}')
    print('Play the song again with  lyricsooo --reveal karaoke')
    return 0


if __name__ == '__main__':
    sys.exit(main())
