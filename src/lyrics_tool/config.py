"""
Configuration management for lyrics-tool
"""
import json
import yaml
from pathlib import Path
from typing import Any, Dict, Optional
from dataclasses import asdict, dataclass


@dataclass
class ProcessorConfig:
    """Configuration for LRC phrase processor"""
    max_phrase_duration: float = 2.5
    min_phrase_duration: float = 0.3
    max_words_per_phrase: int = 8
    split_on_commas: bool = True
    use_onset_detection: bool = False
    onset_blend_factor: float = 0.5


@dataclass
class VisualizerConfig:
    """Configuration for LRC visualizer"""
    default_font: str = "auto"
    refresh_rate: float = 0.05
    reveal: str = "standard"
    word_mode: bool = False
    notes: bool = True
    context: bool = False
    banner_hold: float = 1.5
    offset: float = 0.0
    player: Optional[str] = None
    colors_enabled: bool = True


@dataclass
class ThemeConfig:
    """Where the visualizer sources its lyric/card colours.

    ``color_source`` is any spec understood by ``theme_source.make_color_provider``
    ('art', 'none', 'pywal', 'caelestia', 'matugen', 'fixed:#rrggbb',
    'file:PATH'). For a generic theme file the ``*_key`` fields are dotted paths
    from the JSON root (e.g. 'colours.primary') so any palette format works.
    """
    color_source: str = "art"
    theme_file: Optional[str] = None
    lyric_key: Optional[str] = None
    card_bg_key: Optional[str] = None
    card_fg_key: Optional[str] = None


@dataclass
class PullerConfig:
    """Configuration for LRC puller"""
    search_threads: int = 5          # Concurrent search threads
    download_threads: int = 5        # Concurrent download threads
    request_delay: float = 0.05      # Per-thread delay between requests (seconds)
    max_retries: int = 3             # Retries on network failure
    retry_backoff: float = 0.5       # Backoff multiplier per retry
    prefer_synced: bool = True       # Prefer synced lyrics over plain
    preserve_structure: bool = True  # Mirror audio dir structure in output
    overwrite: bool = False          # Overwrite existing LRC files


class Config:
    """Main configuration manager"""

    def __init__(self, config_file: Optional[Path] = None):
        self.processor = ProcessorConfig()
        self.visualizer = VisualizerConfig()
        self.theme = ThemeConfig()
        self.puller = PullerConfig()

        if config_file and config_file.exists():
            self.load(config_file)

    def load(self, config_file: Path):
        """Load configuration from YAML or JSON file"""
        if config_file.suffix in ['.yaml', '.yml']:
            with open(config_file, 'r', encoding='utf-8') as f:
                data = yaml.safe_load(f)
        elif config_file.suffix == '.json':
            with open(config_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
        else:
            raise ValueError(f"Unsupported config file format: {config_file.suffix}")
        self.update(data)

    def update(self, data: Optional[Dict[str, Any]]):
        """Merge ``data`` in. Unknown keys are ignored; null keeps the default."""
        if data is None:      # an empty file is a valid, empty config
            return
        if not isinstance(data, dict):
            raise ValueError("the top level must be a mapping of sections")
        for name in ('processor', 'visualizer', 'theme', 'puller'):
            section = getattr(self, name)
            values = data.get(name) or {}
            if not isinstance(values, dict):
                raise ValueError(f"'{name}' must be a mapping")
            for key, value in values.items():
                if hasattr(section, key) and value is not None:
                    setattr(section, key, value)

    def save(self, config_file: Path):
        """Save configuration to YAML or JSON file"""
        data = {
            'processor': asdict(self.processor),
            'visualizer': asdict(self.visualizer),
            'theme': asdict(self.theme),
            'puller': asdict(self.puller),
        }

        if config_file.suffix in ['.yaml', '.yml']:
            with open(config_file, 'w') as f:
                yaml.dump(data, f, default_flow_style=False)
        elif config_file.suffix == '.json':
            with open(config_file, 'w') as f:
                json.dump(data, f, indent=2)
        else:
            raise ValueError(f"Unsupported config file format: {config_file.suffix}")

    def to_dict(self) -> Dict[str, Any]:
        return {
            'processor': asdict(self.processor),
            'visualizer': asdict(self.visualizer),
            'theme': asdict(self.theme),
            'puller': asdict(self.puller),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Config':
        config = cls()
        config.update(data)
        return config


def load_config(path: Optional[Path], parser) -> Config:
    """Config for a command: ``--config``, else the user's own file, else defaults.

    Reports a missing or broken file through ``parser.error`` rather than a
    traceback; a config the user asked for must never be skipped silently.
    """
    from .paths import config_file

    if path is None:
        path = config_file()
        if not path.exists():
            return Config()
    elif not path.exists():
        parser.error(f"config file {path} does not exist")
    try:
        return Config(path)
    except (ValueError, OSError, yaml.YAMLError) as e:
        parser.error(f"could not read {path}: {e}")
        raise   # unreachable: parser.error exits
