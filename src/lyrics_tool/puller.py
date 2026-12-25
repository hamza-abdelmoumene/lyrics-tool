"""
Lyrics fetching utilities for lyrics-tool
Handles metadata extraction, LRCLIB API search, and syncedlyrics fallback
"""
import json
import logging
import threading
import time
from pathlib import Path
from typing import Optional, Dict, List, Tuple
from urllib import parse, request
from urllib.error import HTTPError, URLError

# Suppress syncedlyrics verbose logging
logging.getLogger('syncedlyrics').setLevel(logging.CRITICAL)

try:
    from mutagen import File as MutagenFile
    MUTAGEN_AVAILABLE = True
except ImportError:
    MUTAGEN_AVAILABLE = False

try:
    from syncedlyrics import search as syncedlyrics_search
    SYNCEDLYRICS_AVAILABLE = True
except ImportError:
    SYNCEDLYRICS_AVAILABLE = False

# Version/remix patterns to strip from titles
_VERSION_PATTERNS = [
    ' - Nightcore', ' - Slowed', ' - slowed', ' - Sped Up', ' - SPED UP',
    ' - Slowed Down', ' - Slowed & Reverb', ' - Slowed & Reverbed',
    ' - sped up', ' - speed up', ' - spedup', ' - super slowed',
    ' - super spedup', ' - ultra slowed', ' - Instrumental',
    ' - Radio Edit', ' - Extended', ' - extended',
    ' - Single Version', ' - Album Version', ' - Remaster', ' - Remastered',
    ' - Official Audio', ' - Official Video', ' - Lyrics', ' - lyric video',
    ' - Audio', ' - Video', ' - Visualizer', ' - Music Video',
    ' - NIGHTCORE', ' - Hardstyle Slowed', ' - original', ' - old mix',
    ' - v2', ' - v3', ' - Mega Mix', ' - Mega Mix Slowed', ' - VIRAL SLOWED',
    ' - 2009 N3WGR0UNDZ V3RS10N!',
]

_FEAT_MARKERS = [' (feat.', ' (ft.', ' (From ', ' (w ', ' (with ', ' (feat ', ' (ft ']
_BONUS_MARKERS = [' (Bonus)', ' (Bonus Track)', ' (BONUS TRACK)']
_TRAILING_ARTIFACTS = [' 3', ' -3', ' _.', ' -.', ' -)', ' -c', ' 33']
_QUALITY_TAGS = ['[FLAC]', '[MP3]', '[320]', '[256]', '[128]']


# ---------------------------------------------------------------------------
# Metadata extraction
# ---------------------------------------------------------------------------

def get_audio_metadata(filepath: Path) -> Optional[Dict[str, str]]:
    """
    Read artist and title from embedded audio tags via mutagen.
    Returns None if mutagen is unavailable or tags are missing.
    """
    if not MUTAGEN_AVAILABLE:
        return None

    try:
        # ``easy`` gives every container the same "artist"/"title" keys; raw MP3
        # and M4A tags use their own (TPE1, \xa9ART), which a plain lookup misses.
        audio = MutagenFile(filepath, easy=True)
        if audio is None:
            return None
        artist = (audio.get('artist') or [None])[0]
        title = (audio.get('title') or [None])[0]

        if artist and title:
            return {'artist': str(artist), 'title': str(title)}

    except Exception:
        pass

    return None


def _clean_title(raw_title: str) -> str:
    """Strip version/remix/quality noise from a title string.

    Never returns an empty title: a song really called " - Video" keeps its name.
    """
    return _strip_noise(raw_title) or raw_title.strip()


def _strip_noise(title: str) -> str:

    for pattern in _VERSION_PATTERNS:
        if pattern in title:
            title = title.split(pattern)[0]

    for marker in _FEAT_MARKERS:
        if marker in title:
            title = title.split(marker)[0]

    if title.endswith(' (Remix)'):
        title = title[:-8]
    elif ' - Remix' in title:
        title = title.split(' - Remix')[0]

    for marker in _BONUS_MARKERS:
        if marker in title:
            title = title.split(marker)[0]

    title = title.strip()

    for suffix in _TRAILING_ARTIFACTS:
        if title.endswith(suffix):
            title = title[:-len(suffix)].strip()

    if ' #' in title:
        title = title.split(' #')[0].strip()

    title = title.replace('✞︎', '').replace('♬♪', '').strip()
    return title


def extract_metadata_from_filename(filepath: Path) -> Dict[str, Optional[str]]:
    """
    Parse artist and title from filename.
    Expects 'Artist - Title' format; falls back to using the whole stem as title.

    Returns dict with keys: artist, title, full_artist, original_title
    (full_artist and original_title are None when they match the cleaned values)
    """
    stem = filepath.stem
    for tag in _QUALITY_TAGS:
        stem = stem.replace(tag, '')
    stem = stem.strip()

    if ' - ' not in stem:
        return {'artist': '', 'title': stem, 'full_artist': None, 'original_title': None}

    full_artist, full_title = stem.split(' - ', 1)
    full_artist = full_artist.strip()
    full_title = full_title.strip()

    # Take only first credited artist
    artist = full_artist.split(', ')[0].strip() if ', ' in full_artist else full_artist
    title = _clean_title(full_title)

    return {
        'artist': artist,
        'title': title,
        'full_artist': full_artist if full_artist != artist else None,
        'original_title': full_title if full_title != title else None,
    }


def extract_metadata(filepath: Path) -> Dict[str, Optional[str]]:
    """
    Extract artist and title for a file.
    Prefers embedded tags; falls back to filename parsing.
    Always returns full_artist and original_title keys for fallback search strategies.
    """
    tag_meta = get_audio_metadata(filepath)
    filename_meta = extract_metadata_from_filename(filepath)

    if tag_meta:
        return {
            'artist': tag_meta['artist'],
            'title': tag_meta['title'],
            # Keep filename-derived fallbacks even when tags succeed
            'full_artist': filename_meta.get('full_artist'),
            'original_title': filename_meta.get('original_title'),
        }

    return filename_meta


# ---------------------------------------------------------------------------
# API search
# ---------------------------------------------------------------------------

def _get_json(url: str, timeout: float, max_retries: int = 1, retry_backoff: float = 0.5):
    """GET ``url`` as JSON, or None. Retries only what a retry can fix."""
    for attempt in range(max_retries):
        try:
            with request.urlopen(url, timeout=timeout) as resp:
                return json.loads(resp.read().decode())
        except HTTPError as e:
            if e.code < 500 and e.code != 429:
                return None   # "not found" won't change on a second try
        except (URLError, TimeoutError, OSError):
            pass
        except ValueError:
            return None       # not JSON: an error page, not a hiccup
        if attempt < max_retries - 1:
            time.sleep(retry_backoff * (attempt + 1))
    return None


def search_lrclib(
    artist: str,
    title: str,
    duration: Optional[float] = None,
    max_retries: int = 3,
    retry_backoff: float = 0.5,
) -> List[Dict]:
    """
    Query the LRCLIB API. Returns list of result dicts (may be empty).
    Each dict may contain 'syncedLyrics' and/or 'plainLyrics'.

    With ``duration``, results come back closest-length first. The search
    endpoint itself ignores length, and lyrics timed for the radio edit are
    useless on the extended mix.
    """
    params = {'artist_name': artist, 'track_name': title}
    data = _get_json(f"https://lrclib.net/api/search?{parse.urlencode(params)}",
                     15, max_retries, retry_backoff)
    results = [r for r in data if isinstance(r, dict)] if isinstance(data, list) else []
    if duration:
        results.sort(key=lambda r: abs((r.get('duration') or 0) - duration))
    return results


def get_lrclib(
    artist: str,
    title: str,
    album: Optional[str] = None,
    duration: Optional[float] = None,
    timeout: float = 8.0,
    prefer_synced: bool = True,
) -> Optional[str]:
    """
    Exact-match lookup via LRCLIB's /api/get endpoint.

    Faster and more precise than /api/search: a single request that returns one
    record (or 404) instead of a list to scan. Ideal for the currently playing
    track, where artist/title/album/duration are all known from the player.

    Returns synced (preferred) or plain lyrics, or None on any miss/error.
    """
    params: Dict[str, str] = {'artist_name': artist, 'track_name': title}
    if album:
        params['album_name'] = album
    if duration:
        params['duration'] = str(int(round(duration)))
    data = _get_json(f"https://lrclib.net/api/get?{parse.urlencode(params)}", timeout)
    return _pick_lyrics(data, prefer_synced) if isinstance(data, dict) else None


def _pick_lyrics(result: Dict, prefer_synced: bool = True) -> Optional[str]:
    """Extract the best available lyrics string from an LRCLIB result dict."""
    if prefer_synced:
        return result.get('syncedLyrics') or result.get('plainLyrics')
    return result.get('plainLyrics') or result.get('syncedLyrics')


def pick_from_results(results: List[Dict], prefer_synced: bool = True) -> Optional[str]:
    """Best lyrics across a result list, in order.

    The first record often has only plain text while the next one is synced, so
    look through all of them for the preferred kind before settling.
    """
    key = 'syncedLyrics' if prefer_synced else 'plainLyrics'
    for result in results:
        if result.get(key):
            return result[key]
    for result in results:
        text = _pick_lyrics(result, prefer_synced)
        if text:
            return text
    return None


def find_lyrics(artist: str, title: str, album: Optional[str] = None,
                duration: Optional[float] = None, synced: bool = True) -> Optional[str]:
    """Every strategy in turn for one track; returns only the kind asked for.

    Tries LRCLIB's exact lookup on the player's raw metadata (the signature it
    indexes), then on cleaned metadata, then its search, then syncedlyrics.
    """
    from .parser import has_timestamps

    clean_artist = artist.split(', ')[0].strip()
    clean = _clean_title(title)

    def attempts():
        yield get_lrclib(artist, title, album, duration, prefer_synced=synced)
        if (clean_artist, clean) != (artist, title):
            yield get_lrclib(clean_artist, clean, None, duration, prefer_synced=synced)
        yield pick_from_results(search_lrclib(clean_artist, clean, duration), synced)
        if clean != title:
            yield pick_from_results(search_lrclib(clean_artist, title, duration), synced)
        if synced:
            yield search_syncedlyrics(clean_artist, clean)

    for text in attempts():
        if text and has_timestamps(text) == synced:
            return text
    return None


def search_syncedlyrics(artist: str, title: str, timeout: float = 12.0) -> Optional[str]:
    """
    Fallback search using the syncedlyrics library (multi-source).
    Returns raw LRC string or None.

    The library exposes no timeout of its own, so the call is run on a worker
    thread and abandoned after ``timeout`` seconds. Without this a stalled
    provider could hang the caller indefinitely — including the visualizer's
    background fetch, leaving the "finding lyrics" screen spinning forever.
    """
    if not SYNCEDLYRICS_AVAILABLE:
        return None

    box: Dict[str, Optional[str]] = {'result': None}

    def work():
        try:
            box['result'] = syncedlyrics_search(
                f"{artist} {title}", providers=['lrclib', 'netease']) or None
        except Exception:
            box['result'] = None

    th = threading.Thread(target=work, daemon=True)
    th.start()
    th.join(timeout)
    # If it overran, the daemon thread is abandoned (harmless) and we report a
    # miss; a late write to ``box`` after we return is never read.
    return box['result']


def search_song(
    song_info: Tuple[Path, Dict],
    prefer_synced: bool = True,
    request_delay: float = 0.05,
    max_retries: int = 3,
    retry_backoff: float = 0.5,
) -> Dict:
    """
    Search for lyrics for a single song using multiple fallback strategies.
    Stores content at search time to avoid a second fetch during download.

    Returns dict with keys:
        status:  'found' | 'not_found' | 'error'
        song:    the original song_info tuple
        source:  'lrclib' | 'syncedlyrics'  (only when found)
        content: lyrics string              (only when found)
    """
    filepath, metadata = song_info
    time.sleep(request_delay)

    def _lrclib_hit(artist, title) -> Optional[str]:
        results = search_lrclib(
            artist, title,
            max_retries=max_retries,
            retry_backoff=retry_backoff,
        )
        return pick_from_results(results, prefer_synced)

    try:
        artist = metadata['artist']
        title = metadata['title']

        # 1. Cleaned metadata
        content = _lrclib_hit(artist, title)
        if content:
            return {'status': 'found', 'song': song_info, 'source': 'lrclib', 'content': content}

        # 2. Original (uncleaned) title
        original_title = metadata.get('original_title')
        if original_title and original_title != title:
            content = _lrclib_hit(artist, original_title)
            if content:
                return {'status': 'found', 'song': song_info, 'source': 'lrclib', 'content': content}

        # 3. Full artist string (multi-artist files)
        full_artist = metadata.get('full_artist')
        if full_artist and full_artist != artist:
            content = _lrclib_hit(full_artist, title)
            if content:
                return {'status': 'found', 'song': song_info, 'source': 'lrclib', 'content': content}

        # 4. syncedlyrics fallback
        content = search_syncedlyrics(artist, title)
        if content:
            return {'status': 'found', 'song': song_info, 'source': 'syncedlyrics', 'content': content}

        return {'status': 'not_found', 'song': song_info}

    except Exception:
        return {'status': 'error', 'song': song_info}


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def resolve_output_path(
    filepath: Path,
    audio_dir: Path,
    output_dir: Path,
    preserve_structure: bool = True,
) -> Path:
    """
    Determine the .lrc output path for a given audio file.

    If preserve_structure is True, mirrors the relative subdirectory from
    audio_dir into output_dir to prevent filename collisions.
    """
    if preserve_structure:
        try:
            rel = filepath.relative_to(audio_dir)
            out = output_dir / rel.with_suffix('.lrc')
        except ValueError:
            out = output_dir / filepath.with_suffix('.lrc').name
    else:
        out = output_dir / filepath.with_suffix('.lrc').name

    return out


def save_lyrics(content: str, output_path: Path) -> bool:
    """
    Write lyrics content to output_path. Creates parent directories as needed.
    Returns True on success.
    """
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(content)
        return True
    except IOError:
        return False
