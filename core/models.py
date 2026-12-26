from dataclasses import dataclass
from typing import Any, Optional

_PLACEHOLDER_ARTISTS = {
    "",
    "various artists",
    "verschiedene interpreten",
    "diverse",
    "va",
    "v.a.",
    "unknown artist",
    "[unknown artist]",
    "unbekannt",
    "sampler",
    "compilation",
}

_PLACEHOLDER_ALBUMS = {
    "",
    "[unknown album]",
    "unknown album",
    "unbekanntes album",
    "unbekannt",
}

_SAMPLER_ALBUM_KEYWORDS = (
    "bravo hits",
    "fetenhits",
    "kuschelrock",
    "the dome",
    "just the best",
    "now that's what",
    "top 100",
    "charts",
    "sampler",
    "compilation",
    "greatest hits",
    "best of",
    "club sounds",
    "ballermann",
)


def is_placeholder_artist(name: Optional[str]) -> bool:
    return (name or "").strip().lower() in _PLACEHOLDER_ARTISTS


def is_placeholder_album(name: Optional[str]) -> bool:
    return (name or "").strip().lower() in _PLACEHOLDER_ALBUMS


def is_sampler_track(album_artist: str, track_artist: str, album: str) -> bool:
    """Erkennt Sampler-/Compilation-Tracks oder fehlende Album-Metadaten."""
    if is_placeholder_artist(album_artist) or is_placeholder_artist(track_artist):
        return True
    if is_placeholder_album(album):
        return True

    aa_norm = (album_artist or "").strip().lower()
    ta_norm = (track_artist or "").strip().lower()
    if aa_norm and ta_norm and aa_norm != ta_norm:
        return True

    album_norm = (album or "").strip().lower()
    return any(keyword in album_norm for keyword in _SAMPLER_ALBUM_KEYWORDS)


@dataclass
class TrackInfo:
    """Einheitliche Repräsentation eines Songs (Plex oder lokaler Ordner)."""

    id: str
    title: str
    artist: str
    album: str = ""
    album_artist: str = ""
    is_sampler: bool = False
    tag_year: Optional[int] = None
    original_year: Optional[int] = None
    original_artist: Optional[str] = None
    original_album: Optional[str] = None
    year_source: str = "unknown"  # "musicbrainz" | "itunes" | "tag" | "unknown"
    metadata_from_musicbrainz: bool = False
    metadata_source: str = ""  # "musicbrainz" | "itunes" | ""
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

    @property
    def display_artist(self) -> str:
        """Liefert den bevorzugten Interpreten (MusicBrainz vor Tag)."""
        if self.original_artist:
            return self.original_artist
        return self.artist or "Unbekannt"

    @property
    def display_album(self) -> str:
        """Liefert das bevorzugte Album (Originalalbum vor bereinigtem Tag)."""
        if self.original_album:
            return self.original_album
        if is_placeholder_album(self.album):
            return ""
        return self.album


@dataclass
class MusicLibrary:
    """Eine auswählbare Musik-Mediathek oder ein lokaler Ordner."""

    id: str
    title: str
    raw_obj: Any = None


@dataclass
class PlexServerInfo:
    """Ein über den Plex-Account erreichbarer Server (eigen oder freigegeben)."""

    id: str
    name: str
    owned: bool = True
    owner: str = ""
    raw_obj: Any = None

    @property
    def label(self) -> str:
        if self.owned:
            return f"{self.name} (Eigener Server)"
        if self.owner:
            return f"{self.name} (Freigegeben von {self.owner})"
        return f"{self.name} (Freigegeben)"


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
