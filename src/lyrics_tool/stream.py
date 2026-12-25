"""The current lyric as a line of text, for status bars and scripts.

``lyricsooo --stream`` prints one line whenever the lyric (or the play state)
changes and nothing in between, so Waybar, Polybar, eww or a shell loop can show
live lyrics with the same sync engine the visualizer uses.

    text     just the lyric; an empty line when there is none
    json     one object per change, for scripts
    waybar   what Waybar's ``"return-type": "json"`` modules expect
"""
from __future__ import annotations

import json
import sys
import threading
import time
from html import escape
from pathlib import Path
from typing import Optional

from .sync import PlaybackClock, QuantumDetector
from .visualizer_display import _one_line

FORMATS = ('text', 'json', 'waybar')
TICK = 0.1


def format_update(fmt: str, state, line: str, upcoming: str, position: float) -> str:
    """One output row. ``state`` is the player snapshot, or None when idle."""
    line, upcoming = _one_line(line), _one_line(upcoming)
    if fmt == 'text':
        return line
    artist = _one_line(state.artist) if state else ''
    title = _one_line(state.title) if state else ''
    status = (state.status or 'Stopped').lower() if state else 'stopped'
    if fmt == 'waybar':
        # Waybar reads both fields as Pango markup.
        song = ' — '.join(x for x in (artist, title) if x)
        tooltip = '\n'.join(x for x in (song, line, upcoming) if x)
        return json.dumps({'text': escape(line, quote=False), 'alt': status,
                           'class': status, 'tooltip': escape(tooltip, quote=False)},
                          ensure_ascii=False)
    return json.dumps({
        'status': status, 'artist': artist, 'title': title,
        'album': _one_line(state.album) if state else '',
        'line': line, 'next': upcoming,
        'position': round(position, 2),
        'duration': round(state.duration, 2) if state and state.duration else None,
    }, ensure_ascii=False)


def run_stream(lrc_dir: Path, fmt: str = 'text', is_wlrc: bool = False,
               sync_offset: float = 0.0, fetch: bool = True, out=None, should_run=None) -> int:
    """Print the lyric every time it changes, until interrupted.

    ``should_run`` lets a test end the loop. Returns quietly when the reader goes
    away: a bar being restarted is not an error.
    """
    from . import visualizer_main as vm
    from .visualizer_player import get_state, is_ad

    out = out or sys.stdout
    should_run = should_run or (lambda: True)
    lead = vm.LYRIC_LEAD + sync_offset + vm._load_saved_offset()
    clock, quantum = PlaybackClock(), QuantumDetector()
    track = None
    lines: Optional[list] = None
    holder: dict = {}
    sampled = None
    last = None

    def start_fetch(artist, title):
        box: dict = {'done': False, 'lrc': None}

        def work():
            try:
                box['lrc'] = vm.fetch_lyrics_on_the_fly(artist, title, lrc_dir, is_wlrc)
            finally:
                box['done'] = True
        threading.Thread(target=work, daemon=True).start()
        return box

    try:
        while should_run():
            state = get_state()
            if state is None or is_ad(state) or not state.title:
                track, lines, holder, line, upcoming, position = None, None, {}, '', '', 0.0
                state = None
            else:
                key = (state.artist or '', state.title)
                q = quantum.update(state.position)
                if key != track:
                    track, sampled = key, None
                    lines = vm.load_lines(*key, lrc_dir, is_wlrc)
                    holder = start_fetch(*key) if lines is None and fetch else {}
                elif holder.get('done'):
                    if holder['lrc']:
                        lines = vm.load_lines(*key, lrc_dir, is_wlrc, holder['lrc'])
                    holder = {}
                playing = state.status == 'Playing'
                if sampled is None or playing == clock.paused:
                    clock.reset(state.position, state.sampled_at, playing, q)
                elif state.sampled_at != sampled:
                    if playing:
                        clock.correct(state.position, state.sampled_at, q)
                    else:
                        clock.pause(state.position, q)
                sampled = state.sampled_at
                position = clock.position()
                i = vm._index_for(lines, position + lead) if lines else -1
                line = lines[i][1] if lines and i >= 0 else ''
                upcoming = lines[i + 1][1] if lines and i + 1 < len(lines) else ''

            seen = (track, line, state.status if state else None)
            if seen != last:
                last = seen
                print(format_update(fmt, state, line, upcoming, position), file=out, flush=True)
            time.sleep(TICK)
    except KeyboardInterrupt:
        pass
    except BrokenPipeError:
        # Python would complain again when it flushes stdout at exit.
        import os
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
    return 0
