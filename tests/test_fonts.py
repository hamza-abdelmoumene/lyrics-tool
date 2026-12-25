"""Font registry, the auto-fit ladder, and preview rendering.

All built-in and OS-independent: no pyfiglet required (its fonts are optional
and only surface when installed).
"""
from lyrics_tool import fonts
from lyrics_tool import visualizer_display as vd
from lyrics_tool.fonts import (
    FONTS,
    DictFont,
    available_fonts,
    font_description,
    get_font,
)


# ── glyph geometry ───────────────────────────────────────────────────────────

def test_builtin_glyphs_are_rectangular():
    # Every glyph's rows must share one width and match the font height, or
    # block letters would shear apart on screen.
    for name, font in FONTS.items():
        height = len(font['A'])
        for ch, rows in font.items():
            assert len(rows) == height, f"{name}:{ch!r} wrong row count"
            w = len(rows[0])
            assert all(len(r) == w for r in rows), f"{name}:{ch!r} ragged rows"


def test_compact_covers_lyric_charset():
    # compact used to drop digits + punctuation (rendered as blanks); the ladder
    # relies on it, so it must carry the characters lyrics actually use.
    needed = set("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 '.,!?-()")
    missing = needed - set(FONTS['compact'])
    assert not missing, f"compact missing {sorted(missing)}"


# ── resolution ───────────────────────────────────────────────────────────────

def test_get_font_returns_font_object():
    f = get_font('block')
    assert isinstance(f, DictFont)
    assert f.name == 'block' and f.height == 5


def test_auto_returns_largest_first_ladder():
    ladder = get_font('auto')
    assert isinstance(ladder, list)
    assert [f.name for f in ladder] == ['block', 'compact']
    assert ladder[0].height >= ladder[1].height  # largest first


def test_unknown_font_falls_back_to_block():
    # With pyfiglet absent an unknown name must not crash — it degrades to block.
    monkey = fonts._pyfiglet_available
    try:
        fonts._pyfiglet_available = lambda: False
        fonts._FONT_CACHE.pop('totally-not-a-font', None)
        assert get_font('totally-not-a-font').name == 'block'
    finally:
        fonts._pyfiglet_available = monkey


def test_available_fonts_lists_builtins_and_auto():
    names = available_fonts()
    assert names[0] == 'auto'
    for b in ('block', 'shade', 'light', 'compact'):
        assert b in names


def test_font_description_is_nonempty():
    for name in ('auto', 'block', 'compact', 'some-figlet-name'):
        assert font_description(name)


# ── the auto ladder actually avoids plain text ───────────────────────────────

def _art(frame: str) -> bool:
    return any(ch in frame for ch in "█▀▄▓░")


def test_auto_ladder_keeps_ascii_art_in_a_narrow_panel(monkeypatch):
    line = "I decided we weren't gon' speak so"
    auto = get_font('auto')

    # Wide terminal → the big block font fits.
    monkeypatch.setattr(vd, 'get_terminal_size', lambda: (120, 30))
    vd._render_cache.clear()
    assert _art(vd.render_block_text(line, auto))

    # Narrow panel where block alone would have dropped to plain text: the
    # ladder steps down to compact and still shows art.
    monkeypatch.setattr(vd, 'get_terminal_size', lambda: (48, 16))
    vd._render_cache.clear()
    frame = vd.render_block_text(line, auto)
    assert _art(frame)
    # block would need ~41 rows here; the compact rung fits inside 16.
    assert len(frame.split('\n')) == 16


def test_single_font_still_falls_back_to_plain_when_it_cannot_fit(monkeypatch):
    monkeypatch.setattr(vd, 'get_terminal_size', lambda: (30, 10))
    vd._render_cache.clear()
    frame = vd.render_block_text("supercalifragilistic", get_font('block'))
    assert not _art(frame)  # too wide for block at 30 cols → plain text


# ── preview rendering ────────────────────────────────────────────────────────

def test_render_sample_returns_rows():
    rows = vd.render_sample(get_font('compact'), "Hi", 80)
    assert rows and any(r.strip() for r in rows)
    assert len(rows) == get_font('compact').height
