"""
Font definitions for LRC visualizer
Each font is a dictionary mapping characters to list of strings (lines)
"""
import json
from pathlib import Path
from typing import Dict, List


BLOCK_LETTERS = {
    'A': ["  ███  ", " ██ ██ ", "███████", "██   ██", "██   ██"],
    'B': ["██████ ", "██   ██", "██████ ", "██   ██", "██████ "],
    'C': [" █████ ", "██   ██", "██     ", "██   ██", " █████ "],
    'D': ["██████ ", "██   ██", "██   ██", "██   ██", "██████ "],
    'E': ["███████", "██     ", "█████  ", "██     ", "███████"],
    'F': ["███████", "██     ", "█████  ", "██     ", "██     "],
    'G': [" █████ ", "██     ", "██  ███", "██   ██", " █████ "],
    'H': ["██   ██", "██   ██", "███████", "██   ██", "██   ██"],
    'I': ["███", " ██", " ██", " ██", "███"],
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

    def render_row(self, words: List[str]) -> List[str]:
        """Render ``words`` as exactly :attr:`height` equal-width lines."""
        raise NotImplementedError


class DictFont(Font):
    """Built-in font backed by a ``{char: [rows]}`` glyph map (upper-case only)."""

    def __init__(self, name: str, glyphs: Dict[str, List[str]]):
        self.name = name
        self.glyphs = glyphs
        self.height = len(glyphs.get('A', ['']))

    def prep(self, text: str) -> str:
        return text.upper()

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


# Cache built Font objects so repeated get_font() calls are cheap.
_FONT_CACHE: Dict[str, Font] = {}


def available_fonts() -> List[str]:
    """All selectable font names: built-ins first, then curated pyfiglet fonts."""
    names = ['auto'] + list(FONTS.keys())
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
    if name == 'auto':
        return "Auto — biggest built-in that fits; never falls to plain text"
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
