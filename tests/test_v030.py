"""Regressions fixed, and features added, in 0.3.0."""
import io
import json
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from lyrics_tool import cells, karaoke, puller, stream
from lyrics_tool import parser as pr
from lyrics_tool import visualizer_display as vd
from lyrics_tool import visualizer_main as vm
from lyrics_tool import visualizer_player as vp
from lyrics_tool.audio import find_lrc_for_audio
from lyrics_tool.cli_tap import TapSession
from lyrics_tool.config import Config
from lyrics_tool.fonts import BLOCK_LETTERS, fold_text, get_font
from lyrics_tool.players.demo import DemoBackend
from lyrics_tool.processor_main import phrases_to_words, process_long_phrases


def _write(tmp_path, data, name="x.lrc"):
    path = tmp_path / name
    path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    return path


@pytest.fixture
def screen(monkeypatch):
    def size(cols, rows):
        monkeypatch.setattr(vd, "get_terminal_size", lambda: (cols, rows))
        vd._render_cache.clear()
    size(80, 24)
    return size


# ── parsing ──────────────────────────────────────────────────────────────────

def test_repeated_stamps_become_repeated_lines(tmp_path):
    path = _write(tmp_path, "[00:10.00][00:50.00]chorus\n[00:20.00]verse\n")
    assert pr.parse_lrc_simple(path) == [(10.0, "chorus"), (20.0, "verse"), (50.0, "chorus")]


def test_stamp_variants(tmp_path):
    path = _write(tmp_path, "[00:05]a\n[00:06.5]b\n[00:07:25]c\n[100:00.00]d\n")
    assert pr.parse_lrc_simple(path) == [(5.0, "a"), (6.5, "b"), (7.25, "c"), (6000.0, "d")]


def test_offset_tag_shifts_lines_earlier(tmp_path):
    assert pr.parse_lrc_simple(_write(tmp_path, "[offset:+500]\n[00:10.00]a\n")) == [(9.5, "a")]


@pytest.mark.parametrize("data", [
    "﻿[00:01.00]déjà".encode("utf-8"),
    "[00:01.00]déjà".encode("latin-1"),
    "[00:01.00]déjà".encode("utf-16"),
])
def test_any_encoding_is_readable(tmp_path, data):
    assert pr.parse_lrc_simple(_write(tmp_path, data)) == [(1.0, "déjà")]


def test_enhanced_lrc_keeps_word_times_and_round_trips(tmp_path):
    src = "[00:01.00]<00:01.00>hello <00:02.50>you\n"
    line = pr.parse_lrc(_write(tmp_path, src))[0]
    assert line["text"] == "hello you"
    assert line["words"] == [(1.0, "hello"), (2.5, "you")]
    out = tmp_path / "out.lrc"
    pr.write_lrc(out, [line])
    assert out.read_text(encoding="utf-8") == src


def test_timestamp_carries_into_the_minute():
    assert pr.format_timestamp(59.999) == "[01:00.00]"


def test_plain_lyrics_are_not_mistaken_for_synced():
    assert not pr.has_timestamps("just\nwords [chorus]")
    assert pr.has_timestamps("[ar:x]\n[00:01.00]words")


# ── text the block fonts can't draw ──────────────────────────────────────────

@pytest.mark.parametrize("text", ["사랑해요", "حبيبي يا نور", "きみのこえ", "Привет мир", "♪"])
def test_other_scripts_are_shown_not_blanked(screen, text):
    frame = vd.render_block_text(text, get_font("block")).replace(cells.PAD, "")
    assert text in frame


def test_accents_and_curly_quotes_fold_into_block_letters(screen):
    font = get_font("block")
    assert fold_text("Déjà “vu” – don’t") == 'Deja "vu" - don\'t'
    assert vd.render_block_text("été", font) == vd.render_block_text("ete", font)


def test_block_i_is_not_a_bracket():
    assert BLOCK_LETTERS["I"] != BLOCK_LETTERS["]"]


@pytest.mark.parametrize("cols", [9, 20, 41, 80])
def test_wide_text_never_overflows_the_row(screen, cols):
    screen(cols, 12)
    for text in ("사랑해요 오늘 밤도 너를 생각해", "あいしてる" * 6, "mixed 사랑 text here"):
        for row in vd.render_block_text(text, get_font("block")).split("\n"):
            assert len(row) == cols             # one column per cell …
            shown = row.replace(cells.PAD, "")
            assert sum(max(1, cells.char_cells(c)) for c in shown) == cols   # … on screen too


def test_cells_wrap_reports_where_each_word_went():
    lines, places = cells.wrap_words("ab cdefgh ij", 4)
    assert lines == ["ab", "cdef", "gh", "ij"]
    assert places == [[(0, 0, 2)], [(1, 0, 4), (2, 0, 2)], [(3, 0, 2)]]


# ── karaoke ──────────────────────────────────────────────────────────────────

def test_word_edges_do_not_stretch_over_an_instrumental_gap():
    edges = karaoke.word_edges(["short", "line"], 10.0, 60.0)
    assert edges[0] == 10.0 and edges[-1] < 12.0


def test_word_edges_follow_real_timing():
    edges = karaoke.word_edges(["a", "b"], 1.0, 9.0, [(1.0, "a"), (4.0, "b")])
    assert edges[:2] == [1.0, 4.0]
    assert karaoke.progress(edges, 2.5) == 0.5
    assert karaoke.progress(edges, 0.0) == 0.0
    assert karaoke.progress(edges, 99.0) == 2.0


def test_sweep_moves_through_the_words(screen):
    layout = vd.layout_text("GO ON", get_font("block"))
    (row, height, start, end), = layout.words[0]
    assert vd.sung_columns(layout, 0.0) == {}
    half = vd.sung_columns(layout, 0.5)
    assert set(half) == set(range(row, row + height))
    assert start < half[row] < end
    assert vd.sung_columns(layout, 2.0)[row] == layout.words[1][0][3]


def test_sweep_keeps_the_visible_text_intact(screen):
    import re
    layout = vd.layout_text("사랑 love", get_font("block"))
    painted = vd._compose_lyric(layout.frame, None, (200, 100, 50), vd.sung_columns(layout, 1.4))
    assert re.sub(r"\033\[[0-9;]*m", "", painted) == layout.frame.replace(cells.PAD, "")


def test_rtl_words_light_up_whole(screen):
    layout = vd.layout_text("يا ليل", get_font("block"))
    assert vd.sung_columns(layout, 0.1, "يا ليل") == vd.sung_columns(layout, 1.0)


def test_context_lines_yield_to_a_tall_lyric(screen):
    screen(60, 9)
    blank = "\n".join([" " * 60] * 9)
    rows, shades = vd._add_context(blank, "before", "after", 60)
    assert "before" in rows.split("\n")[1] and "after" in rows.split("\n")[7] and len(shades) == 2
    full = "\n".join(["x" * 60] * 9)
    assert vd._add_context(full, "before", "after", 60) == (full, {})


# ── finding the right lyrics ─────────────────────────────────────────────────

def _served(monkeypatch, get=None, search=()):
    def fake(url, *a, **k):
        return get if "/api/get" in url else list(search)
    monkeypatch.setattr(puller, "_get_json", fake)
    monkeypatch.setattr(puller, "search_syncedlyrics", lambda *a, **k: None)


def test_plain_exact_match_does_not_hide_a_synced_search_result(monkeypatch):
    _served(monkeypatch, get={"plainLyrics": "words"},
            search=[{"plainLyrics": "words"}, {"syncedLyrics": "[00:01.00]words"}])
    assert puller.find_lyrics("A", "T") == "[00:01.00]words"
    assert puller.find_lyrics("A", "T", synced=False) == "words"


def test_search_prefers_the_version_of_the_right_length(monkeypatch):
    _served(monkeypatch, search=[
        {"syncedLyrics": "[00:01.00]extended", "duration": 400},
        {"syncedLyrics": "[00:01.00]radio", "duration": 181}])
    assert puller.find_lyrics("A", "T", duration=180.0) == "[00:01.00]radio"


def test_cleaning_never_empties_a_title():
    assert puller._clean_title("Song - Remastered 2011") == "Song"
    assert puller._clean_title(" #1").strip()


def test_mp3_tags_are_read(tmp_path):
    from mutagen.id3 import ID3, TIT2, TPE1
    path = tmp_path / "noname.mp3"
    path.write_bytes(b"\xff\xfb\x90\x00" + b"\x00" * 413 + (b"\xff\xfb\x90\x00" + b"\x00" * 413) * 8)
    tags = ID3()
    tags.add(TPE1(encoding=3, text="Björk"))
    tags.add(TIT2(encoding=3, text="Jóga"))
    tags.save(path)
    assert puller.get_audio_metadata(path) == {"artist": "Björk", "title": "Jóga"}


def test_streamed_title_with_a_dot_is_not_a_file_suffix(tmp_path):
    (tmp_path / "Mr.lrc").write_text("[00:01.00]wrong")
    right = tmp_path / "The Killers - Mr. Brightside.lrc"
    right.write_text("[00:01.00]right")
    found = find_lrc_for_audio(Path("Mr. Brightside"), tmp_path, "The Killers", "Mr. Brightside")
    assert found == right


def test_local_file_urls_are_decoded(monkeypatch):
    from lyrics_tool.players.playerctl import PlayerctlBackend
    backend = PlayerctlBackend()
    monkeypatch.setattr(backend, "_run_playerctl", lambda args: SimpleNamespace(
        returncode=0, stdout="file:///m/My%20Song%20%231.flac\n"))
    assert backend.audio_file() == Path("/m/My Song #1.flac")


# ── processing ───────────────────────────────────────────────────────────────

def test_commas_split_only_between_words_and_only_when_asked():
    lines = [{"timestamp": 0.0, "text": "one, 1,000 two"}, {"timestamp": 2.0, "text": "end"}]
    assert [ln["text"] for ln in process_long_phrases(lines, 9.0)] == ["one", "1,000 two", "end"]
    kept = process_long_phrases(lines, 9.0, split_on_commas=False)
    assert kept[0]["text"] == "one, 1,000 two"


def test_splitting_keeps_real_word_times():
    line = {"timestamp": 0.0, "text": "one, two", "words": [(0.0, "one,"), (3.0, "two")]}
    out = process_long_phrases([line], 5.0)
    assert [(ln["timestamp"], ln["text"]) for ln in out] == [(0.0, "one"), (3.0, "two")]
    assert [w["timestamp"] for w in phrases_to_words([line])] == [0.0, 3.0]


def _cook(monkeypatch, *argv):
    from lyrics_tool import cli_cook
    monkeypatch.setattr("sys.argv", ["lyricsooo-cook", *map(str, argv)])
    return cli_cook.main()


def test_cook_walks_the_library_folders_without_flags(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    raw = tmp_path / "raw" / "Artist" / "Album"
    raw.mkdir(parents=True)
    _write(raw, "[00:01.00]hello\n[00:04.00]there\n", "song.lrc")
    assert _cook(monkeypatch, "--lrc-dir", tmp_path / "raw", "--output-dir", tmp_path / "out") == 0
    assert (tmp_path / "out" / "Artist" / "Album" / "song.lrc").exists()


# ── config ───────────────────────────────────────────────────────────────────

def test_config_tolerates_empty_and_null_but_reports_nonsense(tmp_path):
    assert Config(_write(tmp_path, "", "a.yaml")).visualizer.default_font == "auto"
    cfg = Config(_write(tmp_path, "visualizer:\n  reveal: karaoke\n  offset: null\n", "b.yaml"))
    assert cfg.visualizer.reveal == "karaoke" and cfg.visualizer.offset == 0.0
    with pytest.raises(ValueError):
        Config(_write(tmp_path, "- 1\n", "c.yaml"))


def test_example_config_loads():
    path = Path(vm.__file__).with_name("config_example.yaml")
    cfg = Config(path)
    assert cfg.to_dict() == Config().to_dict()   # it documents the defaults


def test_visualizer_uses_the_config_file(monkeypatch, tmp_path):
    from lyrics_tool import cli_visualizer
    seen = {}
    monkeypatch.setattr(vm, "run_visualizer", lambda **k: seen.update(k))
    monkeypatch.setattr(vp, "set_backend", lambda name: None)
    path = _write(tmp_path, "visualizer: {reveal: glow, offset: 0.4, notes: false}\n", "c.yaml")
    monkeypatch.setattr("sys.argv", ["lyricsooo", "--demo", "--config", str(path), "--offset", "0.1"])
    assert cli_visualizer.main() == 0
    assert (seen["reveal"], seen["sync_offset"], seen["notes"]) == ("glow", 0.1, False)


# ── tracks and tools ─────────────────────────────────────────────────────────

def test_same_title_by_another_artist_is_another_track():
    state = SimpleNamespace(title="Intro", artist="B")
    assert vm._is_other_track(state, "A", "Intro")
    assert not vm._is_other_track(state, "B", "Intro")


def test_custom_lyrics_directory_gets_no_stray_raw_sibling(tmp_path):
    target = tmp_path / "Lyrics"
    path = vm.store_lyrics("[00:01.00]hi", "A/B", "T?", target)
    assert path == target / "AB - T.lrc"
    assert [p.name for p in tmp_path.iterdir()] == ["Lyrics"]


def test_tap_session_orders_undoes_and_saves():
    s = TapSession(["one", "", " two ", "three"], reaction=0.1)
    assert s.texts == ["one", "two", "three"]
    assert s.tap(5.1) and s.tap(4.0)          # scrubbed back: still in order
    assert s.times[0] == pytest.approx(5.0) and s.times[1] > s.times[0]
    assert s.undo() == pytest.approx(s.times[0] + 0.05 - 2.5)
    s.tap(8.1), s.tap(9.1)
    assert s.done and not s.tap(10.0)
    assert [ln["text"] for ln in s.lines()] == ["one", "two", "three"]


def test_stream_prints_each_line_once(monkeypatch, tmp_path):
    DemoBackend.write_lyrics(tmp_path)
    backend = DemoBackend()
    backend.seek(5.3)
    monkeypatch.setattr(vp, "_backend", backend)
    monkeypatch.setattr(vm, "_load_saved_offset", lambda: 0.0)
    out, stop = io.StringIO(), time.monotonic() + 0.7
    stream.run_stream(tmp_path, "text", fetch=False, out=out,
                      should_run=lambda: time.monotonic() < stop)
    assert out.getvalue().splitlines() == [
        "we let the evening tune itself", "a streetlight kept the second hand"]


def test_waybar_output_escapes_markup():
    state = DemoBackend().snapshot()._replace(title="R&B <3")
    row = json.loads(stream.format_update("waybar", state, "you & me", "", 1.0))
    assert row["text"] == "you &amp; me" and "R&amp;B &lt;3" in row["tooltip"]
    assert row["class"] == "playing"


def test_cards_are_saved_for_any_script(tmp_path):
    from lyrics_tool.card import save_card
    for text in ("paper moon", "사랑해요"):
        path = save_card(text, "Artist", f"Title {text}", get_font("auto"), directory=tmp_path)
        assert path.suffix in (".png", ".svg") and path.stat().st_size > 500


def test_held_key_is_not_swallowed(monkeypatch):
    import os
    from lyrics_tool import keyinput
    if keyinput.IS_WINDOWS:
        pytest.skip("POSIX path")
    r, w = os.pipe()
    reader = keyinput.KeyReader()
    reader._active, reader._fd = True, r
    os.write(w, b"++++")
    assert [reader.get() for _ in range(5)] == ["+"] * 4 + [None]
    os.write(w, b"\x1b[A")
    assert reader.get() is None                # arrows aren't bound here
    os.close(r), os.close(w)


def test_visualizer_loop_quits_on_q(monkeypatch, tmp_path):
    DemoBackend.write_lyrics(tmp_path)
    monkeypatch.setattr(vp, "_backend", DemoBackend())
    keys = iter([None] * 6 + ["r", "q"])
    monkeypatch.setattr(vm.KeyReader, "get", lambda self: next(keys, None))
    monkeypatch.setattr("sys.stdout", io.StringIO())
    t = threading.Thread(target=vm.run_visualizer, daemon=True, kwargs=dict(
        lrc_dir=tmp_path, font_data=get_font("auto"), cover_color=False, banner_hold=0.1))
    t.start()
    t.join(8)
    assert not t.is_alive()
