"""Lyric cards: the line on screen as a picture worth sharing.

Draws the same block letters the terminal shows, on the album's colour, with the
song credited underneath. PNG through Pillow; where Pillow is missing, or has no
font for the script at hand, the card is an SVG and the viewer supplies one.
"""
from __future__ import annotations

import re
import subprocess
import time
from pathlib import Path
from typing import List, Optional, Tuple
from xml.sax.saxutils import escape

from . import cells
from .fonts import FONTS, DictFont
from .visualizer_display import _as_fonts, _pack_block_lines, _one_line

RGB = Tuple[int, int, int]

SIZE = (1200, 1200)
MARGIN = 96
FOOTER = 170                      # height kept for the credit
DEFAULT_ACCENT: RGB = (232, 190, 110)
CELL_ASPECT = 0.62                # cell width / height, as in a terminal


def _scale(rgb: RGB, f: float) -> RGB:
    return tuple(max(0, min(255, int(round(c * f)))) for c in rgb)  # type: ignore[return-value]


def _hex(rgb: RGB) -> str:
    return '#%02x%02x%02x' % rgb


def _palette(bg: Optional[RGB], accent: Optional[RGB]) -> Tuple[RGB, RGB, RGB]:
    """``(top, bottom, ink)``: a dark gradient from the cover, letters on it."""
    ink = accent or DEFAULT_ACCENT
    peak = max(max(bg), 1) if bg else 1
    # Normalise brightness so a white cover and a black one both give a ground
    # the light ink reads on.
    tone = _scale(bg, 86 / peak) if bg else _scale(ink, 0.26)
    return tone, _scale(tone, 0.32), ink


def _runs(line: str) -> List[Tuple[int, int, str]]:
    """Horizontal runs of equal glyphs: ``(column, length, glyph)``."""
    return [(m.start(), len(m.group()), m.group()[0]) for m in re.finditer(r'([^ ])\1*', line)]


def _block_rects(text: str, font) -> Optional[List[Tuple[float, float, float, float]]]:
    """Letters of ``text`` as rectangles filling the card's text area, or None."""
    fonts = [f for f in _as_fonts(font) if isinstance(f, DictFont) and f.name in ('block', 'compact')]
    face = fonts[0] if fonts else DictFont('block', FONTS['block'])
    if not face.covers(text) or not face.prep(text).strip():
        return None
    area_w, area_h = SIZE[0] - 2 * MARGIN, SIZE[1] - 2 * MARGIN - FOOTER
    # Try every sensible wrap and keep the one with the biggest letters.
    best = None
    for cols in range(24, 140, 4):
        lines, width = _pack_block_lines(text, face, cols)
        if not width:
            continue
        cell_h = min(area_h / len(lines), area_w / (width * CELL_ASPECT))
        if best is None or cell_h > best[0]:
            best = (cell_h, lines)
    if best is None:
        return None
    cell_h, lines = best
    cell_h = min(cell_h, 44.0)
    cell_w = cell_h * CELL_ASPECT
    top = MARGIN + (area_h - cell_h * len(lines)) / 2
    rects = []
    for r, line in enumerate(lines):
        # Trailing gap of the last letter isn't part of the word: center without it.
        left = (SIZE[0] - (len(line) - 1) * cell_w) / 2
        for col, length, glyph in _runs(line):
            y, h = top + r * cell_h, cell_h
            if glyph == '▀':
                h /= 2
            elif glyph == '▄':
                y, h = y + h / 2, h / 2
            rects.append((left + col * cell_w, y, length * cell_w, h))
    return rects


def _wrap_big(text: str) -> Tuple[List[str], int]:
    """Lines and pixel size for text set in a normal font."""
    for size, cols in ((110, 17), (84, 23), (64, 30), (48, 40)):
        lines = [ln.replace(cells.PAD, '') for ln in cells.wrap(text, cols)]
        if len(lines) * size * 1.45 <= SIZE[1] - 2 * MARGIN - FOOTER:
            break
    return lines, size


def _svg(text: str, artist: str, title: str, font, colors) -> str:
    top, bottom, ink = colors
    w, h = SIZE
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">',
        '<defs><linearGradient id="g" x1="0" y1="0" x2="0.35" y2="1">'
        f'<stop offset="0" stop-color="{_hex(top)}"/><stop offset="1" stop-color="{_hex(bottom)}"/>'
        '</linearGradient></defs>',
        f'<rect width="{w}" height="{h}" fill="url(#g)"/>',
    ]
    rects = _block_rects(text, font)
    if rects is not None:
        path = ''.join(f'M{x:.1f} {y:.1f}h{rw:.1f}v{rh:.1f}h{-rw:.1f}z' for x, y, rw, rh in rects)
        out.append(f'<path fill="{_hex(ink)}" d="{path}"/>')
    else:
        lines, size = _wrap_big(text)
        y = MARGIN + (h - 2 * MARGIN - FOOTER - len(lines) * size * 1.45) / 2 + size
        for line in lines:
            out.append(f'<text x="{w / 2}" y="{y:.0f}" font-size="{size}" font-weight="700" '
                       f'font-family="sans-serif" text-anchor="middle" fill="{_hex(ink)}">'
                       f'{escape(line)}</text>')
            y += size * 1.45
    for body, y, size, color in ((title, h - MARGIN - 48, 40, (244, 244, 244)),
                                 (artist, h - MARGIN, 30, (190, 190, 190))):
        out.append(f'<text x="{w / 2}" y="{y}" font-size="{size}" font-family="sans-serif" '
                   f'text-anchor="middle" fill="{_hex(color)}">{escape(body)}</text>')
    return '\n'.join(out) + '\n</svg>\n'


def _font_for(text: str, size: int):
    """A Pillow font able to draw ``text``, or None.

    fontconfig knows which installed font covers which character; Pillow's own
    fallback only has Latin.
    """
    from PIL import ImageFont

    wanted = sorted({ord(c) for c in text if not c.isspace()})
    pattern = 'sans:bold' + (':charset=' + ' '.join(f'{c:x}' for c in wanted) if wanted else '')
    try:
        found = subprocess.run(['fc-match', '-f', '%{file}', pattern], capture_output=True,
                               text=True, timeout=3).stdout.strip()
        if found:
            font = ImageFont.truetype(found, size)
            # fc-match always answers with its best guess: check it really covers.
            missing = bytes(font.getmask('\U0010ffff'))
            if all(bytes(font.getmask(chr(c))) != missing for c in wanted if c > 0x7e):
                return font
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    if text.isascii():
        try:
            return ImageFont.load_default(size)
        except TypeError:          # Pillow < 10.1 has only a tiny bitmap font
            return None
    return None


def _png(path: Path, text: str, artist: str, title: str, font, colors) -> bool:
    """Draw the card with Pillow. False when it can't be done justice here."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return False
    top, bottom, ink = colors
    w, h = SIZE
    # Two pixels scaled up make a smooth gradient without touching every row.
    grad = Image.new('RGB', (1, 2))
    grad.putpixel((0, 0), top)
    grad.putpixel((0, 1), bottom)
    image = grad.resize((w, h), Image.Resampling.BICUBIC)
    draw = ImageDraw.Draw(image)

    title_font, artist_font = _font_for(title, 40), _font_for(artist, 30)
    if title_font is None or artist_font is None:
        return False
    rects = _block_rects(text, font)
    if rects is not None:
        for x, y, rw, rh in rects:
            draw.rectangle((round(x), round(y), round(x + rw) - 1, round(y + rh) - 1), fill=ink)
    else:
        lines, size = _wrap_big(text)
        big = _font_for(text, size)
        if big is None:
            return False
        y = MARGIN + (h - 2 * MARGIN - FOOTER - len(lines) * size * 1.45) / 2 + size * 0.72
        for line in lines:
            draw.text((w / 2, y), line, font=big, fill=ink, anchor='mm')
            y += size * 1.45

    def credit(body, face, y, fill):
        while body and draw.textlength(body, font=face) > w - 2 * MARGIN:
            body = body[:-2].rstrip() + '…' if len(body) > 2 else ''
        draw.text((w / 2, y), body, font=face, fill=fill, anchor='mm')

    credit(title, title_font, h - MARGIN - 62, (244, 244, 244))
    credit(artist, artist_font, h - MARGIN - 8, (190, 190, 190))
    image.save(path)
    return True


def save_card(text: str, artist: str, title: str, font=None, bg: Optional[RGB] = None,
              accent: Optional[RGB] = None, directory: Optional[Path] = None) -> Path:
    """Save ``text`` as a picture; returns its path. Raises ``OSError`` on failure."""
    from .paths import cards_dir, ensure_dir

    text, artist, title = _one_line(text), _one_line(artist), _one_line(title)
    folder = ensure_dir(directory or cards_dir())
    slug = ''.join(c if c.isalnum() else '-' for c in title.lower())
    slug = re.sub('-+', '-', slug).strip('-')[:40] or 'lyric'
    stem = f'{slug}-{time.strftime("%Y%m%d-%H%M%S")}'
    colors = _palette(bg, accent)
    png = folder / f'{stem}.png'
    if _png(png, text, artist, title, font, colors):
        return png
    svg = folder / f'{stem}.svg'
    svg.write_text(_svg(text, artist, title, font, colors), encoding='utf-8')
    return svg
