from dataclasses import dataclass
from typing import Any, Optional


@dataclass
class TrackInfo:
    """Einheitliche Repräsentation eines Songs (Plex oder lokaler Ordner)."""

    id: str
    title: str
    artist: str
    album: str = ""
    tag_year: Optional[int] = None
    original_year: Optional[int] = None
    year_source: str = "unknown"  # "musicbrainz" | "tag" | "unknown"
    stream_url: Optional[str] = None
    file_path: Optional[str] = None
    source: str = "plex"  # "plex" | "local"
    raw_obj: Any = None

    @property
    def display_year(self) -> Optional[int]:
        """Liefert das bevorzugte Erscheinungsjahr (Originaljahr vor Tag-Jahr)."""
        if self.original_year is not None:
            return self.original_year
        return self.tag_year


@dataclass
class MusicLibrary:
    """Eine auswählbare Musik-Mediathek oder ein lokaler Ordner."""

    id: str
    title: str
    raw_obj: Any = None


@dataclass
class PlayerDevice:
    """Ein verfügbares Abspielgerät."""

    id: str
    name: str
    device_type: str
    is_local_pc: bool = False
    raw_obj: Any = None

    @property
    def label(self) -> str:
        if self.is_local_pc:
            return "Dieser PC (Lokal)"
        return f"{self.name} ({self.device_type})"


LOCAL_PC_DEVICE = PlayerDevice(
    id="local_pc",
    name="Dieser PC",
    device_type="Lokal",
    is_local_pc=True,
)
