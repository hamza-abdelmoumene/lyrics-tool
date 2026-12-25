"""
Font definitions for LRC visualizer
Each font is a dictionary mapping characters to list of strings (lines)
"""
import json
import unicodedata
from pathlib import Path
from typing import Dict, List, Tuple

from . import cells


BLOCK_LETTERS = {
    'A': ["  ███  ", " ██ ██ ", "███████", "██   ██", "██   ██"],
    'B': ["██████ ", "██   ██", "██████ ", "██   ██", "██████ "],
    'C': [" █████ ", "██   ██", "██     ", "██   ██", " █████ "],
    'D': ["██████ ", "██   ██", "██   ██", "██   ██", "██████ "],
    'E': ["███████", "██     ", "█████  ", "██     ", "███████"],
    'F': ["███████", "██     ", "█████  ", "██     ", "██     "],
    'G': [" █████ ", "██     ", "██  ███", "██   ██", " █████ "],
    'H': ["██   ██", "██   ██", "███████", "██   ██", "██   ██"],
    'I': ["████", " ██ ", " ██ ", " ██ ", "████"],
    'J': ["     ██", "     ██", "     ██", "██   ██", " █████ "],
    'K': ["██   ██", "██  ██ ", "█████  ", "██  ██ ", "██   ██"],
    'L': ["██     ", "██     ", "██     ", "██     ", "███████"],
    'M': ["██   ██", "███ ███", "███████", "██ █ ██", "██   ██"],
    'N': ["██   ██", "███  ██", "████ ██", "██ ████", "██   ██"],
    'O': [" █████ ", "██   ██", "██   ██", "██   ██", " █████ "],
    'P': ["██████ ", "██   ██", "██████ ", "██     ", "██     "],
    'Q': [" █████ ", "██   ██", "██   ██", "██  ███", " ██████"],
    'R': ["██████ ", "██   ██", "██████ ", "██  ██ ", "██   ██"],
    'S': [" █████ ", "██     ", " █████ ", "     ██", " █████ "],
    'T': ["███████", "  ██   ", "  ██   ", "  ██   ", "  ██   "],
    'U': ["██   ██", "██   ██", "██   ██", "██   ██", " █████ "],
    'V': ["██   ██", "██   ██", "██   ██", " ██ ██ ", "  ███  "],
    'W': ["██   ██", "██   ██", "██ █ ██", "███████", "███ ███"],
    'X': ["██   ██", " ██ ██ ", "  ███  ", " ██ ██ ", "██   ██"],
    'Y': ["██   ██", " ██ ██ ", "  ███  ", "  ██   ", "  ██   "],
    'Z': ["███████", "    ██ ", "  ███  ", " ██    ", "███████"],
    ' ': ["    ", "    ", "    ", "    ", "    "],
    '0': [" █████ ", "██   ██", "██   ██", "██   ██", " █████ "],
    '1': ["  ██   ", " ███   ", "  ██   ", "  ██   ", "███████"],
    '2': [" █████ ", "██   ██", "   ███ ", " ██    ", "███████"],
    '3': [" █████ ", "██   ██", "  ████ ", "██   ██", " █████ "],
    '4': ["██   ██", "██   ██", "███████", "     ██", "     ██"],
    '5': ["███████", "██     ", "██████ ", "     ██", "██████ "],
    '6': [" █████ ", "██     ", "██████ ", "██   ██", " █████ "],
    '7': ["███████", "     ██", "    ██ ", "   ██  ", "  ██   "],
    '8': [" █████ ", "██   ██", " █████ ", "██   ██", " █████ "],
    '9': [" █████ ", "██   ██", " ██████", "     ██", " █████ "],
    '[': ["███", "██ ", "██ ", "██ ", "███"],
    ']': ["███", " ██", " ██", " ██", "███"],
    "'": ["██", "██", "  ", "  ", "  "],
    ',': ["  ", "  ", "  ", "██", "█ "],
    '.': ["  ", "  ", "  ", "  ", "██"],
    '!': ["██", "██", "██", "  ", "██"],
    '?': [" ███ ", "█   █", "   █ ", "     ", "  █  "],
    '-': ["      ", "      ", "██████", "      ", "      "],
    '(': [" ██", "██ ", "██ ", "██ ", " ██"],
    ')': ["██ ", " ██", " ██", " ██", "██ "],
    ':': ["  ", "██", "  ", "██", "  "],
    ';': ["  ", "██", "  ", "██", "█ "],
    '/': ["    ██", "   ██ ", "  ██  ", " ██   ", "██    "],
    '\\': ["██    ", " ██   ", "  ██  ", "   ██ ", "    ██"],
    '"': ["██ ██", "██ ██", "     ", "     ", "     "],
    '&': [" ███  ", "█   █ ", " ███  ", "█ █ █ ", " ███ █"],
    '#': [" █ █ ", "█████", " █ █ ", "█████", " █ █ "],
    '*': ["█ █ █", " ███ ", "█████", " ███ ", "█ █ █"],
    '+': ["  ██  ", "  ██  ", "██████", "  ██  ", "  ██  "],
    '=': ["      ", "██████", "      ", "██████", "      "],
    '<': ["   ██ ", "  ██  ", " ██   ", "  ██  ", "   ██ "],
    '>': [" ██   ", "  ██  ", "   ██ ", "  ██  ", " ██   "],
    '@': [" ████ ", "█    █", "█ ██ █", "█ ██ █", " ████ "],
}


COMPACT_LETTERS = {
    'A': ["▄▀▄", "█▀█", "▀ ▀"],
    'B': ["█▀▄", "█▀▄", "▀▀ "],
    'C': ["▄▀▀", "█  ", "▀▀▀"],
    'D': ["█▀▄", "█ █", "▀▀ "],
    'E': ["█▀▀", "█▀ ", "▀▀▀"],
    'F': ["█▀▀", "█▀ ", "▀  "],
    'G': ["▄▀▀", "█ ▀", "▀▀▀"],
    'H': ["█ █", "█▀█", "▀ ▀"],
    'I': ["█", "█", "▀"],
    'J': [" █", " █", "▀ "],
    'K': ["█ █", "█▀ ", "▀ ▀"],
    'L': ["█  ", "█  ", "▀▀▀"],
    'M': ["█▄▀▄█", "█ ▀ █", "▀   ▀"],
    'N': ["█▄█", "█ █", "▀ ▀"],
    'O': ["▄▀▀▄", "█  █", "▀▀▀ "],
    'P': ["█▀▄", "█▀ ", "▀  "],
    'Q': ["▄▀▀▄", "█ ▀█", "▀▀ ▀"],
    'R': ["█▀▄", "█▀▄", "▀ ▀"],
    'S': ["▄▀▀", " ▀▄", "▀▀ "],
    'T': ["▀█▀", " █ ", " ▀ "],
    'U': ["█ █", "█ █", "▀▀▀"],
    'V': ["█ █", "█ █", " ▀ "],
    'W': ["█   █", "█ ▄ █", "▀▀▀▀▀"],
    'X': ["█ █", " ▀ ", "▀ ▀"],
    'Y': ["█ █", " ▀ ", " ▀ "],
    'Z': ["▀▀█", " █ ", "█▀▀"],
    ' ': ["   ", "   ", "   "],
    '0': ["▄▀▄", "█ █", "▀▄▀"],
    '1': ["▄█ ", " █ ", "▄█▄"],
    '2': ["▀▀▄", "▄▀ ", "▀▀▀"],
    '3': ["▀▀▄", " ▀▄", "▀▀ "],
    '4': ["█ █", "▀▀█", "  ▀"],
    '5': ["█▀▀", "▀▀▄", "▀▀ "],
    '6': ["▄▀▀", "█▀▄", "▀▀ "],
    '7': ["▀▀█", " ▄▀", " █ "],
    '8': ["▄▀▄", "▄▀▄", "▀▄▀"],
    '9': ["▄▀▄", "▀▀█", "▀▀ "],
    "'": ["█", "▀", " "],
    '.': [" ", " ", "▄"],
    ',': [" ", " ", "▖"],
    '!': ["█", "█", "▄"],
    '?': ["▀▀▄", " ▄▀", " ▄ "],
    '-': ["   ", "▄▄▄", "   "],
    '(': ["▄▀", "█ ", "▀▄"],
    ')': ["▀▄", " █", "▄▀"],
    ':': [" ", "█", "█"],
    ';': [" ", "█", "▖"],
    '&': ["▄▀▖", "▄▀▄", "▀▀▘"],
    '"': ["█ █", "▀ ▀", "   "],
}


def _refill(glyphs: Dict[str, List[str]], ch: str) -> Dict[str, List[str]]:
    """Return a copy of a block font with the solid ``█`` fill swapped for ``ch``.

    A cheap way to spin off texture variants (shade ▓, light ░) that stay
    pixel-identical in shape and width to the original, so they can never
    misalign — only their density on screen changes.
    """
    return {k: [row.replace('█', ch) for row in rows] for k, rows in glyphs.items()}


SHADE_LETTERS = _refill(BLOCK_LETTERS, '▓')
LIGHT_LETTERS = _refill(BLOCK_LETTERS, '░')


# Built-in per-character fonts, always available (no dependencies). The registry
# keeps the raw dicts; :func:`get_font` wraps them in a :class:`Font`.
FONTS: Dict[str, Dict[str, List[str]]] = {
    'block': BLOCK_LETTERS,
    'shade': SHADE_LETTERS,
    'light': LIGHT_LETTERS,
    'compact': COMPACT_LETTERS,
}

# One-line descriptions for the preview / picker.
_BUILTIN_DESC = {
    'block': "Solid 5-row heavy blocks (the classic)",
    'shade': "Block letters with a softer ▓ shaded fill",
    'light': "Block letters in a faint ░ dotted fill",
    'compact': "Slim 3-row half-block — fits narrow panels",
}

# Auto-fit ladder: try these built-ins largest-first and keep the biggest that
# fits the current terminal before ever dropping to plain text. Only reliable,
# always-present fonts belong here so behaviour is deterministic without pyfiglet.
_LADDER = ('block', 'compact')

# A curated slice of pyfiglet's 500+ FIGlet fonts, surfaced only when pyfiglet is
# installed (optional — the tool never depends on it). Chosen for legibility and
# a spread of sizes/styles; names that clash with a built-in are dropped.
_FIGLET_CURATED = (
    'standard', 'slant', 'small', 'mini', 'big', 'banner', 'shadow',
    'ansi_shadow', 'doom', 'digital', 'bubble', 'script', 'term',
    'small_slant', 'colossal', 'cyberlarge', 'isometric1', 'bloody',
)


def _pyfiglet_available() -> bool:
    try:
        import pyfiglet  # noqa: F401
        return True
    except Exception:
        return False


# Letters and punctuation that don't decompose to ASCII under NFKD but have an
# obvious stand-in a block font can draw.
_FOLD = str.maketrans({
    '\u2018': "'", '\u2019': "'", '\u201b': "'", '\u02bc': "'", '`': "'", '\u00b4': "'",
    '\u201c': '"', '\u201d': '"', '\u201e': '"', '\u00ab': '"', '\u00bb': '"',
    '\u2010': '-', '\u2011': '-', '\u2012': '-', '\u2013': '-', '\u2014': '-', '\u2015': '-',
    'ß': 'ss', 'ẞ': 'SS', 'æ': 'ae', 'Æ': 'AE', 'œ': 'oe', 'Œ': 'OE',
    'ø': 'o', 'Ø': 'O', 'ł': 'l', 'Ł': 'L', 'đ': 'd', 'Đ': 'D', 'ð': 'd', 'Ð': 'D',
    'þ': 'th', 'Þ': 'Th', 'ı': 'i', '¿': None, '¡': None,
})


def fold_text(text: str) -> str:
    """Reduce ``text`` to the plain letters a glyph font can draw.

    "Déjà vu" becomes "Deja vu" and curly quotes become straight ones. Letters
    from other scripts pass through untouched, so :meth:`Font.covers` can tell
    that the line needs a different renderer.
    """
    if text.isascii():
        return text
    out = []
    for ch in text.translate(_FOLD):
        base = unicodedata.normalize('NFKD', ch)
        # Only Latin letters lose their marks: elsewhere (Arabic, Hindi, Korean
        # jamo) the "marks" are part of the spelling.
        out.append(''.join(c for c in base if not unicodedata.combining(c))
                   if base[:1].isascii() else ch)
    return ''.join(out)


class Font:
    """A renderable art font: turns a row of words into fixed-height ASCII rows.

    Two implementations back it — :class:`DictFont` (built-in per-character
    glyph maps) and :class:`FigletFont` (optional pyfiglet fonts). The renderer
    only ever talks to this interface, so both kinds pack/wrap/centre the same.
    """

    name: str = "?"
    height: int = 1

    def prep(self, text: str) -> str:
        """Case-fold the text the way this font expects before splitting words."""
        return text

    def covers(self, text: str) -> bool:
        """Whether every letter and digit of ``text`` has a glyph.

        Punctuation doesn't count: losing a stray symbol is fine, losing the
        words is not.
        """
        return all(ch.isascii() for ch in fold_text(text) if ch.isalnum())

    def render_row(self, words: List[str]) -> List[str]:
        """Render ``words`` as exactly :attr:`height` equal-width lines."""
        raise NotImplementedError

    def word_spans(self, words: List[str]) -> List[Tuple[int, int]]:
        """``(start, end)`` columns of each word within :meth:`render_row`."""
        spans = []
        for i, word in enumerate(words):
            end = max((len(r) for r in self.render_row(words[:i + 1])), default=0)
            own = max((len(r) for r in self.render_row([word])), default=0)
            spans.append((max(0, end - own), end))
        return spans


class DictFont(Font):
    """Built-in font backed by a ``{char: [rows]}`` glyph map (upper-case only)."""

    def __init__(self, name: str, glyphs: Dict[str, List[str]]):
        self.name = name
        self.glyphs = glyphs
        self.height = len(glyphs.get('A', ['']))

    def prep(self, text: str) -> str:
        text = fold_text(text).upper()
        # Symbols without a glyph (♪, …, emoji) would leave holes; drop them.
        return ''.join(c for c in text if c in self.glyphs or c.isspace() or c.isalnum())

    def covers(self, text: str) -> bool:
        return all(c in self.glyphs for c in fold_text(text).upper() if c.isalnum())

    def render_row(self, words: List[str]) -> List[str]:
        glyphs, height = self.glyphs, self.height
        space_glyph = glyphs.get(' ', ['    '] * height)
        space_width = len(space_glyph[0])
        lines = ['' for _ in range(height)]
        for wi, word in enumerate(words):
            if wi > 0:
                for i in range(height):
                    lines[i] += ' ' * (space_width + 1)
            for char in word.upper():
                glyph = glyphs.get(char)
                if glyph is None:
                    for i in range(height):
                        lines[i] += ' ' * (space_width + 1)
                    continue
                gw = len(glyph[0])
                for i in range(height):
                    cell = glyph[i] if i < len(glyph) else ' ' * gw
                    lines[i] += cell + ' '
        return lines


class FigletFont(Font):
    """Optional font rendered through pyfiglet (only if the package is present)."""

    def __init__(self, name: str):
        from pyfiglet import Figlet
        # A huge width disables pyfiglet's own wrapping — we wrap by words ourselves.
        self._fig = Figlet(font=name, width=100_000)
        self.name = name
        # Fix a stable height from a sample with caps + descenders.
        self.height = max(1, len(self._trim(self._raw("Ag1?"))))

    def _raw(self, text: str) -> List[str]:
        return self._fig.renderText(text).split("\n")

    @staticmethod
    def _trim(rows: List[str]) -> List[str]:
        while rows and rows[0].strip() == "":
            rows.pop(0)
        while rows and rows[-1].strip() == "":
            rows.pop()
        return rows

    def prep(self, text: str) -> str:
        return ''.join(c for c in fold_text(text) if c.isascii())

    def render_row(self, words: List[str]) -> List[str]:
        rows = self._trim(self._raw(" ".join(words)))
        if not rows:
            rows = [""]
        width = max((len(r) for r in rows), default=0)
        rows = [r.ljust(width) for r in rows]
        # Normalise to the font's fixed height (pad short, clip tall descenders).
        if len(rows) < self.height:
            rows += [" " * width for _ in range(self.height - len(rows))]
        elif len(rows) > self.height:
            rows = rows[: self.height]
        return rows


class PlainFont(Font):
    """The terminal's own text, one row high: the rung below every art font.

    It can draw any script the terminal can, so it carries lyrics in Korean,
    Arabic or Greek, and Latin lines in panels too small for block letters.
    """

    name = 'plain'
    height = 1

    def prep(self, text: str) -> str:
        return cells.widen(text)

    def covers(self, text: str) -> bool:
        return True

    def render_row(self, words: List[str]) -> List[str]:
        return [' '.join(words)]

    def word_spans(self, words: List[str]) -> List[Tuple[int, int]]:
        spans, col = [], 0
        for word in words:
            w = cells.width(word)
            spans.append((col, col + w))
            col += w + 1
        return spans


PLAIN = PlainFont()


# Cache built Font objects so repeated get_font() calls are cheap.
_FONT_CACHE: Dict[str, Font] = {}


def available_fonts() -> List[str]:
    """All selectable font names: built-ins first, then curated pyfiglet fonts."""
    names = ['auto'] + list(FONTS.keys()) + ['plain']
    if _pyfiglet_available():
        try:
            import pyfiglet
            have = set(pyfiglet.FigletFont.getFonts())
        except Exception:
            have = set()
        for fig in _FIGLET_CURATED:
            if fig in have and fig not in FONTS and fig not in names:
                names.append(fig)
    return names


def font_description(name: str) -> str:
    if name == 'plain':
        return "Your terminal's own font, in any script"
    if name == 'auto':
        return "Auto — biggest built-in that fits; plain text only as a last resort"
    if name in _BUILTIN_DESC:
        return _BUILTIN_DESC[name]
    if name in FONTS:
        return "Custom font"
    return "FIGlet font (pyfiglet)"


def get_font(name: str = 'block'):
    """Resolve a font *name* to something the renderer can draw.

    Returns a single :class:`Font` for a concrete font, or a **list** of
    ``Font`` (largest-first ladder) for the special name ``'auto'`` — the
    renderer accepts either and, given a ladder, keeps the biggest that fits.
    Unknown names fall back to the block font.
    """
    if name == 'auto':
        return [get_font(n) for n in _LADDER]
    if name == 'plain':
        return PLAIN

    cached = _FONT_CACHE.get(name)
    if cached is not None:
        return cached

    font: Font
    if name in FONTS:
        font = DictFont(name, FONTS[name])
    elif _pyfiglet_available():
        try:
            font = FigletFont(name)
        except Exception:
            font = DictFont('block', BLOCK_LETTERS)
    else:
        font = DictFont('block', BLOCK_LETTERS)

    _FONT_CACHE[name] = font
    return font


def render_text(text: str, font_name: str = 'block') -> List[str]:
    """
    Render text using specified font.
    
    Args:
        text: Text to render
        font_name: Name of font to use
        
    Returns:
        List of strings, one per line of the rendered text
    """
    font = FONTS.get(font_name, BLOCK_LETTERS)
    text = text.upper()

    # Get height from first character
    height = len(font.get('A', ['']))
    lines = ['' for _ in range(height)]

    for char in text:
        if char in font:
            char_lines = font[char]
            for i in range(height):
                if i < len(char_lines):
                    lines[i] += char_lines[i] + ' '
                else:
                    lines[i] += ' ' * (len(char_lines[0]) + 1)
        else:
            # Unknown character - use space
            space_width = len(font.get(' ', ['    '])[0])
            for i in range(height):
                lines[i] += ' ' * (space_width + 1)

    return lines


def load_fonts_from_json(json_path: Path) -> Dict[str, Dict[str, List[str]]]:
    """
    Load custom fonts from JSON file.
    
    JSON format:
    {
        "font_name": {
            "A": ["line1", "line2", ...],
            "B": ["line1", "line2", ...],
            ...
        }
    }
    """
    with open(json_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def register_font(name: str, font_data: Dict[str, List[str]]):
    """Register a custom font"""
    FONTS[name] = font_data
    _FONT_CACHE.pop(name, None)
