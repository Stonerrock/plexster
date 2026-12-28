import json
import os
import sys
from dataclasses import dataclass
from typing import Optional, Tuple

from core.i18n import SUPPORTED_LANGUAGES, detect_system_language, set_language, t


DEFAULT_URL = "http://localhost:32400"
DEFAULT_QUEUE_SIZE = 3
MIN_QUEUE_SIZE = 1
MAX_QUEUE_SIZE = 10


def get_base_dir() -> str:
    """Gibt das Basisverzeichnis zurück (funktioniert auch als PyInstaller-EXE)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_config_file() -> str:
    """Liefert den aktiven Pfad zu config.json (überschreibbar via PLEXSTER_CONFIG_PATH)."""
    env_path = os.environ.get("PLEXSTER_CONFIG_PATH", "").strip()
    if env_path:
        return env_path
    return os.path.join(get_base_dir(), "config.json")


CONFIG_FILE = get_config_file()


def clamp_queue_size(value) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return DEFAULT_QUEUE_SIZE
    return max(MIN_QUEUE_SIZE, min(MAX_QUEUE_SIZE, parsed))


@dataclass
class AppConfig:
    """Persistente App-Konfiguration (ohne GUI-Abhängigkeiten)."""

    url: str = DEFAULT_URL
    token: str = ""
    queue_size: int = DEFAULT_QUEUE_SIZE
    source_mode: str = "plex"  # "plex" | "local"
    local_folder: str = ""
    musicbrainz_enabled: bool = False
    plex_enabled: bool = True
    plex_server_id: str = ""
    plex_server_name: str = ""
    year_lookup_order: str = "itunes_first"  # "itunes_first" | "musicbrainz_first"
    language: str = ""  # "" = Systemsprache erkennen, sonst "de" | "en"


def load_config(path: Optional[str] = None) -> Tuple[AppConfig, Optional[str]]:
    """Lädt config.json abwärtskompatibel (mit Fallback auf PLEX_URL / PLEX_TOKEN)."""
    target_path = path if path is not None else get_config_file()
    cfg = AppConfig()
    error: Optional[str] = None

    raw = {}
    if os.path.exists(target_path):
        try:
            with open(target_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                raw = loaded
        except Exception as e:
            error = t("log.config_read_error", error=e)

    url = str(raw.get("url", "")).strip()
    token = str(raw.get("token", "")).strip()

    if not url:
        url = os.environ.get("PLEX_URL", "").strip() or DEFAULT_URL
    if not token:
        token = os.environ.get("PLEX_TOKEN", "").strip()

    source_mode = str(raw.get("source_mode", "plex")).strip().lower()
    if source_mode not in ("plex", "local"):
        source_mode = "plex"

    plex_enabled = bool(raw.get("plex_enabled", True))
    if not plex_enabled:
        source_mode = "local"

    year_lookup_order = str(raw.get("year_lookup_order", "itunes_first")).strip().lower()
    if year_lookup_order not in ("itunes_first", "musicbrainz_first"):
        year_lookup_order = "itunes_first"

    language = str(raw.get("language", "")).strip().lower()
    if language not in SUPPORTED_LANGUAGES:
        language = detect_system_language()
    set_language(language)

    cfg.url = url
    cfg.token = token
    cfg.queue_size = clamp_queue_size(raw.get("queue_size", DEFAULT_QUEUE_SIZE))
    cfg.source_mode = source_mode
    cfg.local_folder = str(raw.get("local_folder", "")).strip()
    cfg.musicbrainz_enabled = bool(raw.get("musicbrainz_enabled", False))
    cfg.plex_enabled = plex_enabled
    cfg.plex_server_id = str(raw.get("plex_server_id", "")).strip()
    cfg.plex_server_name = str(raw.get("plex_server_name", "")).strip()
    cfg.year_lookup_order = year_lookup_order
    cfg.language = language
    return cfg, error


def save_config(cfg: AppConfig, path: Optional[str] = None) -> Optional[str]:
    """Speichert die Konfiguration formatiert als UTF-8 JSON."""
    target_path = path if path is not None else get_config_file()
    order = cfg.year_lookup_order if cfg.year_lookup_order in ("itunes_first", "musicbrainz_first") else "itunes_first"
    lang = cfg.language if cfg.language in SUPPORTED_LANGUAGES else detect_system_language()
    payload = {
        "url": cfg.url.strip(),
        "token": cfg.token.strip(),
        "queue_size": clamp_queue_size(cfg.queue_size),
        "source_mode": cfg.source_mode if cfg.source_mode in ("plex", "local") else "plex",
        "local_folder": cfg.local_folder.strip(),
        "musicbrainz_enabled": bool(cfg.musicbrainz_enabled),
        "plex_enabled": bool(cfg.plex_enabled),
        "plex_server_id": cfg.plex_server_id.strip(),
        "plex_server_name": cfg.plex_server_name.strip(),
        "year_lookup_order": order,
        "language": lang,
    }
    try:
        parent = os.path.dirname(os.path.abspath(target_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(target_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        return None
    except Exception as e:
        return t("log.config_save_error", error=e)
