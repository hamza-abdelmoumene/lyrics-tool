"""
LRC file parsing utilities
Shared by all tools in the lyrics-tool package

Understands the LRC dialects found in the wild, not just the one LRCLIB serves:

* ``[mm:ss]``, ``[mm:ss.xx]``, ``[mm:ss.xxx]`` and ``[mm:ss:xx]`` stamps;
* several stamps on one line (``[00:10.00][00:50.00]chorus``) for repeats;
* the ``[offset:±ms]`` tag;
* "enhanced" LRC, where ``<mm:ss.xx>`` tags time each word.
"""
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

_STAMP = r'(\d{1,3}):(\d{1,2}(?:[.:]\d{1,3})?)'
_LINE_STAMP_RE = re.compile(r'\s*\[' + _STAMP + r'\]')
_WORD_STAMP_RE = re.compile(r'<' + _STAMP + r'>')
_OFFSET_RE = re.compile(r'^\s*\[offset:\s*([+-]?\d+)\s*\]', re.IGNORECASE | re.MULTILINE)


def _seconds(minutes: str, seconds: str) -> float:
    return int(minutes) * 60 + float(seconds.replace(':', '.'))


def read_lyrics_text(path: Path) -> str:
    """Read a lyrics file whatever encoding its author's editor left it in.

    Plenty of ``.lrc`` files predate UTF-8 or carry a byte-order mark. A stray
    byte must never cost the listener the whole song, so the last resort is
    Latin-1, which can decode anything.
    """
    data = Path(path).read_bytes()
    if data[:2] in (b'\xff\xfe', b'\xfe\xff'):
        return data.decode('utf-16', errors='replace')
    for encoding in ('utf-8-sig', 'cp1252'):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode('latin-1')


def has_timestamps(text: Optional[str]) -> bool:
    """Whether ``text`` carries any timed line, i.e. is synced rather than plain."""
    return any(_LINE_STAMP_RE.match(line) for line in (text or '').splitlines())


def _split_words(body: str) -> Tuple[str, List[Tuple[float, str]]]:
    """Split enhanced-LRC ``body`` into its plain text and ``[(time, word)]``."""
    parts = _WORD_STAMP_RE.split(body)
    # split() yields: lead, min, sec, text, min, sec, text, …
    words: List[Tuple[float, str]] = []
    pieces = [parts[0]]
    for i in range(1, len(parts), 3):
        start = _seconds(parts[i], parts[i + 1])
        pieces.append(parts[i + 2])
        words.extend((start, word) for word in parts[i + 2].split())
    text = ' '.join(''.join(pieces).split())
    # Only trust the word timing when it accounts for every word of the line.
    if [word for _, word in words] != text.split():
        words = []
    return text, words


def parse_lrc_text(text: str) -> List[Dict]:
    """Parse LRC ``text`` into ``{'timestamp', 'text'[, 'words']}`` dicts.

    ``words`` is present only when the source timed each word (enhanced LRC): a
    list of ``(seconds, word)``. Lines come back sorted by time.
    """
    match = _OFFSET_RE.search(text)
    # Per the format, a positive offset makes the lyrics appear sooner.
    shift = int(match.group(1)) / 1000.0 if match else 0.0

    lines: List[Dict] = []
    for raw in text.splitlines():
        stamps = []
        pos = 0
        stamp = _LINE_STAMP_RE.match(raw)
        while stamp:
            stamps.append(_seconds(*stamp.groups()))
            pos = stamp.end()
            stamp = _LINE_STAMP_RE.match(raw, pos)
        if not stamps:
            continue
        body, words = _split_words(raw[pos:])
        if not body:
            continue
        for start in stamps:
            line: Dict = {'timestamp': max(0.0, start - shift), 'text': body}
            if words and len(stamps) == 1:
                line['words'] = [(max(0.0, t - shift), w) for t, w in words]
            lines.append(line)
    return sorted(lines, key=lambda x: x['timestamp'])


def parse_lrc(lrc_path: Path) -> List[Dict]:
    """Parse an LRC file; see :func:`parse_lrc_text` for the shape of the result."""
    return parse_lrc_text(read_lyrics_text(lrc_path))


def parse_lrc_simple(lrc_path: Path) -> List[Tuple[float, str]]:
    """Parse an LRC file into plain ``(timestamp, text)`` tuples."""
    return [(line['timestamp'], line['text']) for line in parse_lrc(lrc_path)]


def format_timestamp(seconds: float) -> str:
    """Format seconds as an LRC timestamp, ``[MM:SS.xx]``."""
    # Work in whole centiseconds so 59.999 carries into the minute instead of
    # printing an impossible "[00:60.00]".
    centis = max(0, int(round(seconds * 100)))
    minutes, rest = divmod(centis, 6000)
    return f"[{minutes:02d}:{rest // 100:02d}.{rest % 100:02d}]"


def format_line(line: Dict) -> str:
    """One LRC row for ``line``, keeping its per-word timing when it has any."""
    words = line.get('words')
    if words:
        text = ' '.join(f"<{format_timestamp(t)[1:-1]}>{w}" for t, w in words)
    else:
        text = line['text']
    return f"{format_timestamp(line['timestamp'])}{text}"


def write_lrc(output_path: Path, lines: List[Dict], metadata: Dict = None, header_comments: List[str] = None):
    """
    Write LRC file with proper formatting.

    Args:
        output_path: Path to output LRC file
        lines: List of dicts with 'timestamp' and 'text' keys
        metadata: Optional metadata dict (title, artist, etc.)
        header_comments: Optional list of header comment lines
    """
    with open(output_path, 'w', encoding='utf-8') as f:
        # Write header comments if provided
        if header_comments:
            for comment in header_comments:
                if not comment.startswith('#'):
                    comment = '# ' + comment
                f.write(f"{comment}\n")

        # Write metadata if provided
        if metadata:
            for key, tag in (('title', 'ti'), ('artist', 'ar'), ('album', 'al'), ('by', 'by')):
                if metadata.get(key):
                    f.write(f"[{tag}:{metadata[key]}]\n")
            f.write("\n")

        # Write lyrics
        for line in sorted(lines, key=lambda x: x['timestamp']):
            f.write(format_line(line) + "\n")
