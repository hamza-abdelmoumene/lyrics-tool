"""Terminal cell arithmetic: how wide is this text on screen?

The renderer composes whole frames as strings and indexes them by column, which
only works while one character is one cell. Korean, Japanese and Chinese glyphs
take two, and combining marks (Arabic harakat, Hindi vowel signs) take none, so
``len()`` misaligns or wraps the frame for a large share of the world's lyrics.

The trick used here: a wide character is followed by :data:`PAD`, a stand-in for
the second cell it covers. Every column index then stays true, and the final
paint simply drops the pads. ``PAD`` is NUL, which :func:`sanitize_text
<lyrics_tool.visualizer_display.sanitize_text>` strips from all outside text, so
it can never occur by accident.
"""
from __future__ import annotations

import unicodedata
from typing import List, Tuple

PAD = '\x00'


def char_cells(ch: str) -> int:
    """Cells ``ch`` occupies: 0 (combining), 1 or 2 (wide)."""
    if ch < '̀':
        return 1
    if unicodedata.category(ch) in ('Mn', 'Me', 'Cf'):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ('W', 'F') else 1


def widen(text: str) -> str:
    """Insert a :data:`PAD` after every wide character."""
    if text.isascii():
        return text
    text = unicodedata.normalize('NFC', text)
    return ''.join(ch + PAD if char_cells(ch) == 2 else ch for ch in text)


def width(padded: str) -> int:
    """On-screen width of already :func:`widen`-ed text."""
    if padded.isascii():
        return len(padded)
    return sum(1 if ch == PAD else min(1, char_cells(ch)) for ch in padded)


def _clusters(padded: str) -> List[Tuple[str, int]]:
    """Split into ``(chunk, cells)`` so pads and marks stay with their base."""
    out: List[Tuple[str, int]] = []
    for ch in padded:
        if out and (ch == PAD or (ch > '̀' and char_cells(ch) == 0)):
            chunk, cells = out[-1]
            out[-1] = (chunk + ch, cells + (1 if ch == PAD else 0))
        elif ch == PAD:
            out.append((' ', 1))   # the glyph it belonged to was cut away
        else:
            out.append((ch, 1))
    return out


def fit(padded: str, cols: int) -> str:
    """Pad or cut ``padded`` to exactly ``cols`` cells, never halving a glyph."""
    if padded.isascii() and PAD not in padded:
        return padded.ljust(cols)[:cols]
    out, used = [], 0
    for chunk, cells in _clusters(padded):
        if used + cells > cols:
            break
        out.append(chunk)
        used += cells
    return ''.join(out) + ' ' * (cols - used)


def columns(padded: str) -> List[str]:
    """``padded`` as one entry per cell (a wide glyph's second cell is ``''``)."""
    if padded.isascii() and PAD not in padded:
        return list(padded)
    out: List[str] = []
    for chunk, cells in _clusters(padded):
        out.append(chunk.replace(PAD, ''))
        if cells == 2:
            out.append('')
    return out


# One word's place in wrapped text: a list of (line, start column, end column).
# More than one entry when the word itself had to be broken.
Segments = List[Tuple[int, int, int]]


def wrap_words(text: str, cols: int) -> Tuple[List[str], List[Segments]]:
    """Wrap plain ``text`` to ``cols`` cells; returns widened lines + word places.

    Breaks at spaces, and inside a word only when the word alone is too long,
    which is the normal case for scripts written without spaces.
    """
    cols = max(1, cols)
    lines: List[str] = []
    places: List[Segments] = []
    current, used = '', 0
    for word in widen(text).split():
        w = width(word)
        if current and used + 1 + w <= cols:
            places.append([(len(lines), used + 1, used + 1 + w)])
            current, used = f'{current} {word}', used + 1 + w
            continue
        if current:
            lines.append(current)
        current, used = '', 0
        place: Segments = []
        for chunk, size in _clusters(word):
            if used + size > cols and current:
                place.append((len(lines), 0, used))
                lines.append(current)
                current, used = '', 0
            current += chunk
            used += size
        place.append((len(lines), 0, used))
        places.append(place)
    if current:
        lines.append(current)
    return lines or [''], places


def wrap(text: str, cols: int) -> List[str]:
    """Just the lines of :func:`wrap_words`."""
    return wrap_words(text, cols)[0]
