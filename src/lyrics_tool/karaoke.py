"""Word timing for the karaoke reveal: how far into the line is the singer?

Enhanced LRC says when each word starts. Everything else only times the line, so
the words inside it are estimated from their syllables: a line is sung at a
roughly steady syllable rate and then held, rather than stretched evenly over
whatever instrumental gap follows it.
"""
from __future__ import annotations

from bisect import bisect_right
from typing import List, Sequence, Tuple

from .processor_main import count_syllables

# Seconds one syllable takes at an unhurried singing pace. A line whose slot is
# longer than its words need finishes early and stays lit.
SYLLABLE = 0.34
# Share of a tightly-packed line's slot spent singing; the rest is the breath
# before the next line, so the sweep always completes before the flip.
FILL = 0.94


def word_weight(word: str) -> float:
    """Relative time ``word`` takes to sing."""
    letters = [c for c in word if c.isalnum()]
    if not letters:
        return 0.3
    if word.isascii():
        return float(count_syllables(word))
    if letters[0] >= '\u1100':        # Hangul, kana, Han: one glyph, one syllable
        return float(len(letters))
    return max(1.0, len(letters) / 2.5)


def word_edges(words: Sequence[str], start: float, end: float,
               timed: Sequence[Tuple[float, str]] = ()) -> List[float]:
    """``len(words) + 1`` times: when each word starts, then when the last ends."""
    if not words:
        return [start]
    weights = [word_weight(w) for w in words]
    if timed and len(timed) == len(words):
        starts = [t for t, _ in timed]
        last = min(max(end, starts[-1]), starts[-1] + weights[-1] * SYLLABLE * 1.5)
        return starts + [last]
    slot = max(0.05, end - start) * FILL
    total = sum(weights)
    slot = min(slot, total * SYLLABLE)
    edges, at = [start], 0.0
    for w in weights:
        at += w
        edges.append(start + slot * at / total)
    return edges


def progress(edges: Sequence[float], pos: float) -> float:
    """Words sung by ``pos``: 2.5 means two whole words and half the third."""
    n = len(edges) - 1
    if n <= 0 or pos <= edges[0]:
        return 0.0
    if pos >= edges[-1]:
        return float(n)
    i = min(n - 1, bisect_right(edges, pos) - 1)
    span = edges[i + 1] - edges[i]
    return i + (min(1.0, (pos - edges[i]) / span) if span > 0 else 1.0)
