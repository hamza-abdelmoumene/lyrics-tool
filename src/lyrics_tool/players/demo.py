"""A pretend player, so the visualizer can be tried with no music running.

``lyricsooo --demo`` plays an invented song on a loop. The words below were
written for this project; nothing is downloaded and no real player is touched.
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

from .base import NowPlaying, PlayerBackend

ARTIST = "Vesper Lake"
TITLE = "Lantern Weather"
LENGTH = 47.0

# Enhanced LRC, so the karaoke reveal has real word timing to follow.
LRC = """\
[00:02.00]<00:02.00>we <00:02.25>let <00:02.55>the <00:02.75>evening <00:03.35>tune <00:03.80>itself
[00:05.60]<00:05.60>a <00:05.80>streetlight <00:06.55>kept <00:06.95>the <00:07.10>second <00:07.60>hand
[00:09.40]<00:09.40>the <00:09.60>radio <00:10.30>hummed <00:10.80>a <00:10.95>lower <00:11.45>key
[00:13.00]<00:13.00>and <00:13.25>every <00:13.75>window <00:14.35>turned <00:14.85>to <00:15.10>gold
[00:17.00]we traced the map of what we knew
[00:20.60]the quiet took its favourite chair
[00:24.20]and every star was ours to keep
[00:27.80]till morning rearranged the sky
[00:31.60]we named the colour of the dark
[00:35.20]and called it home
[00:38.40]for one more night
[00:42.00]♪
"""


class DemoBackend(PlayerBackend):
    name = "demo"

    def __init__(self) -> None:
        self._started = time.monotonic()

    @classmethod
    def available(cls) -> bool:
        return False   # only ever by request, never auto-detected

    def snapshot(self) -> Optional[NowPlaying]:
        now = time.monotonic()
        return NowPlaying("Playing", (now - self._started) % LENGTH, ARTIST, TITLE,
                          "Evening Static", LENGTH, "demo", now)

    def seek(self, position: float) -> bool:
        self._started = time.monotonic() - position
        return True

    @staticmethod
    def write_lyrics(directory: Path) -> None:
        """Put the song's lyrics where the visualizer will look for them."""
        (directory / f"{ARTIST} - {TITLE}.lrc").write_text(LRC, encoding="utf-8")
