# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.3.0] — 2026-12-25

### Added
- **Karaoke reveal** (`--reveal karaoke`): words light up as they are sung. Uses
  real word timing from enhanced LRC when the file has it, and a syllable-based
  estimate otherwise.
- **`lyricsooo-tap`**: sync a song nobody has synced yet by pressing Space along
  with it. Looks the words up on LRCLIB or takes a text file.
- **Lyric cards**: press `c` to save the current line as an image in the album's
  colours, in any script.
- **`--stream [text|json|waybar]`**: the synced line for status bars and scripts.
- **`--demo`**: try the visualizer with no player, music or network.
- **`--context`**: the previous and next lines, dimly, above and below.
- **Live keys**: `r` reveal, `x` context, `n` notes, `c` card, `?` help, `q` quit.
- **Auto-fitting font** (`--font auto`, now the default): a long line steps down to
  a compact font before giving up on block letters. Plus `shade`, `light` and
  `plain` fonts, optional FIGlet fonts (`[fonts]` extra), `--preview-fonts` and
  `--list-fonts`.
- `~/.config/lyrics-tool/config.yaml` is read automatically.
- `lyricsooo-fetch --yes` for unattended runs.

### Fixed
- **Lyrics in Korean, Japanese, Arabic, Cyrillic and other scripts showed an empty
  screen.** They are now set in the terminal's own font, with wide characters
  measured properly. Accented letters and curly quotes draw as block letters.
- `lyricsooo-cook` skipped every file inside a subfolder, which is where
  `lyricsooo-fetch` puts them, and processed nothing at all without extra flags.
- `lyricsooo-cook --wlrc --audio-dir` crashed without librosa even when onset
  detection was off, and `--no-split-commas` did nothing.
- `lyricsooo --config` was accepted and ignored.
- Lines with several timestamps (`[00:10][00:50]chorus`), word tags, `[offset:]`,
  whole-second stamps, a byte-order mark or a non-UTF-8 encoding were dropped,
  garbled or crashed the visualizer.
- A plain-text match on LRCLIB hid the synced version of the same song, and search
  ignored the track's length.
- MP3 tags were never read, so `lyricsooo-fetch` always guessed from the filename.
- Local files with spaces or other escaped characters in their path weren't found.
- Two songs with the same title in a row ("Intro") kept the first one's lyrics.
- Holding `+` / `-` registered only the first press.
- Titles with a dot ("Mr. Brightside") could pick up another song's lyrics.
- A dropped connection marked a song as having no lyrics until restart.
- The block letter `I` looked exactly like `]`, and `1,000` was split at its comma.
- With a custom `--lrc-dir`, a stray `raw` folder appeared next to it.

### Changed
- The visualizer runs on the terminal's alternate screen, so quitting (or closing
  the terminal) brings your scrollback back untouched.
- `lyricsooo-fetch` no longer asks for thread counts; use the flags or the config.

## [0.2.4] — 2026-09-30

### Added
- `--version` on `lyricsooo`, `lyricsooo-fetch` and `lyricsooo-cook`.

## [0.2.3] — 2026-09-30

### Fixed
- **No more flash of the previous line with cmus and other whole-second
  players** ([#9](https://github.com/hamza-abdelmoumene/lyrics-tool/issues/9)).
  Players that publish their position truncated to whole seconds made every
  second tick look like a seek, so the clock snapped back by up to a second and
  the previous lyric briefly reappeared after each new one. Coarse positions are
  now detected and treated as a window (`[12, 13)`) rather than a point, the
  seek detector tolerates the truncation, pause/resume no longer jump back, and
  the display never steps back a line for a sliver of clock correction.
- **Near-zero CPU when idle or in the background**
  ([#9](https://github.com/hamza-abdelmoumene/lyrics-tool/issues/9)). The Linux
  backend used to spawn `playerctl` about eight times a second — ~10% of a core
  even with the music paused. It now keeps one `playerctl --follow` process that
  reports track changes, play/pause and seeks as they happen, and reads the
  position only briefly after each of those events: ~0.2–0.5% of a core while
  playing, ~0.15% paused. Lyric sync accuracy is unchanged.

### Changed
- Lint rules are pinned explicitly (`E4`, `E7`, `E9`, `F`) so a newer ruff that
  widens its default rule set can't fail CI on unchanged code.
- Auto-detect rechecks which player to follow every 4 s (10 s while the
  followed player is playing) instead of every second.

## [0.2.2] — 2026-07-23

### Fixed
- **Auto-detect now follows the music that's actually playing.** With several
  MPRIS players alive at once, the visualizer could latch onto whatever sorted
  first by name — so a stopped chat-app voice message or a paused browser tab
  would hijack the panel from the track you were listening to. The player is now
  resolved by preferring a *Playing* source and breaking ties toward known music
  apps, instead of trusting `playerctl`'s name-ordered pick.
- Chat / telephony / meeting apps (Telegram, Discord, Signal, Slack, Zoom, …)
  join web browsers in the default ignore list, and ignore matching is now
  case-insensitive on the player's base name — previously `--ignore-player`
  matched case-sensitively, so a player registering with capitals slipped
  through. Pass `--ignore-player ''` to follow anything.

## [0.2.1] — 2026-07-22

### Added
- Album-art colour tinting on macOS (`nowplaying-cli` artwork) and best-effort on
  Windows (SMTC session thumbnail), in addition to Linux — written to a temp file
  the cover extractor reads like any other art source.
- **Distribution.** `lyrics-tool` is now installable from
  [PyPI](https://pypi.org/project/lyrics-tool/) (`pipx install lyrics-tool`) and
  the [AUR](https://aur.archlinux.org/packages/lyrics-tool) (`lyrics-tool` and
  `lyrics-tool-git`).

### Changed
- `release.yml` now always publishes a GitHub Release (with the sdist + wheel
  attached) on a `v*` tag; PyPI publishing is gated behind the `PUBLISH_TO_PYPI`
  repository variable so tagging never fails before it's configured.
- The GitHub Release step is now idempotent (create-or-upload with `--clobber`),
  so re-running a release tag refreshes its assets instead of failing.

## [0.2.0] — 2026-07-21

The cross-platform release: `lyricsooo` now follows your player on Linux,
Windows, and macOS through one pluggable backend layer.

### Added

- **Cross-platform now-playing backends.** A new `lyrics_tool.players` package
  abstracts the media source behind a single `NowPlaying` snapshot:
  - `playerctl` — Linux/BSD via MPRIS (the reference backend; full art support).
  - `smtc` — Windows via the System Media Transport Controls (`winsdk`,
    installed with the `[windows]` extra). Position is extrapolated from the
    session's last-update time so the sync clock tracks in real time.
  - `nowplaying-cli` — macOS via the `nowplaying-cli` helper.
  The right backend is auto-selected per OS; override with `--player-backend`
  or `$LYRICSOOO_PLAYER_BACKEND`. If none is available the offline tools still
  work and the visualizer shows its idle screen with a hint.
- **Cross-platform keyboard input** (`lyrics_tool.keyinput`): the live sync
  nudges and the `--select` picker now work on Windows (`msvcrt`) as well as
  POSIX, and the Windows console is switched into ANSI/VT mode automatically.
- **New line-reveal effects** `fade` (soft per-line fade-in) and `glow` (the
  active line gently breathes), selectable with `--reveal` or in `--select`.
- Windows and macOS install paths, an AUR `PKGBUILD` under `packaging/`, and a
  PyPI Trusted-Publishing release workflow.
- Project docs: `SECURITY.md`, `CODE_OF_CONDUCT.md`, this changelog, issue/PR
  templates, and Dependabot.

### Changed

- `visualizer_player` is now a thin, stable facade over the selected backend —
  its public API (`get_state`, `get_art_url`, `get_track_full`, `is_ad`,
  `PlayerState`, `set_player`, `set_ignored`) is unchanged.
- CI now runs the suite on Linux (Python 3.9–3.13) **and** Windows + macOS.
- README reframed as genuinely cross-platform, with a per-OS live-sync matrix
  and refreshed previews.

### Removed

- The `--cava` reactive spectrum frame and its external `cava` dependency, in
  favour of the pure-Python `fade`/`glow` reveals (portable, no subprocess).

### Security

- Untrusted lyric and track-metadata text is stripped of terminal control
  bytes (including `ESC`) before display, preventing ANSI-escape injection from
  crafted lyrics or titles. See [`SECURITY.md`](SECURITY.md).

## [0.1.0]

Initial public release.

- Three commands: `lyricsooo` (live block-letter visualizer), `lyricsooo-fetch`
  (batch LRCLIB download), `lyricsooo-cook` (phrase/word preparation).
- Phrase- and word-level (`.lrc` / `.wlrc`) sync with a phase-locked playback
  clock, diff rendering, floating notes, glitch track-announce, ad-break screen,
  and typewriter reveal.
- Universal, pluggable colour sources (album art, pywal, caelestia, matugen,
  `fixed:`/`file:`), zero-config XDG data directories, and a stubbed-player test
  suite that runs with no playerctl, audio, or network.

[Unreleased]: https://github.com/hamza-abdelmoumene/lyrics-tool/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/hamza-abdelmoumene/lyrics-tool/compare/v0.2.4...v0.3.0
[0.2.4]: https://github.com/hamza-abdelmoumene/lyrics-tool/compare/v0.2.3...v0.2.4
[0.2.3]: https://github.com/hamza-abdelmoumene/lyrics-tool/compare/v0.2.2...v0.2.3
[0.2.2]: https://github.com/hamza-abdelmoumene/lyrics-tool/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/hamza-abdelmoumene/lyrics-tool/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/hamza-abdelmoumene/lyrics-tool/releases/tag/v0.2.0
[0.1.0]: https://github.com/hamza-abdelmoumene/lyrics-tool/tree/1ec0fbf
