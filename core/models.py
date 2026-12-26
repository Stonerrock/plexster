import re
from dataclasses import dataclass
from typing import Any, Optional

from core.i18n import t

_PLACEHOLDER_ARTISTS = {
    "",
    "various artists",
    "various",
    "verschiedene interpreten",
    "diverse",
    "diverse interpreten",
    "va",
    "v.a.",
    "unknown artist",
    "[unknown artist]",
    "unknown",
    "unbekannt",
    "unbekannter interpret",
    "artist",
    "sampler",
    "compilation",
    "none",
    "n/a",
}

_PLACEHOLDER_TITLES = {
    "",
    "unbekannt",
    "unknown",
    "untitled",
    "no title",
    "kein titel",
    "none",
    "n/a",
}

_GENERIC_TITLE_RE = re.compile(
    r"^(?:(?:audio\s*track|track|titel|title|song|spure?n?|cd\s*track|disk\s*track)\s*[-_#.]?\s*\d+|\d+)\s*$",
    re.IGNORECASE,
)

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


def is_placeholder_title(title: Optional[str]) -> bool:
    """Erkennt leere oder generische Track-Titel (z. B. 'Track 01', 'AudioTrack 04')."""
    cleaned = (title or "").strip()
    if cleaned.lower() in _PLACEHOLDER_TITLES:
        return True
    return bool(_GENERIC_TITLE_RE.match(cleaned))


def has_generic_metadata(artist: Optional[str], title: Optional[str]) -> bool:
    """Prüft, ob Interpret oder Titel offensichtliche Platzhalter sind."""
    return is_placeholder_artist(artist) or is_placeholder_title(title)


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
        """Liefert den bevorzugten Interpreten (MusicBrainz/iTunes vor Tag)."""
        if self.original_artist:
            return self.original_artist
        return self.artist or t("common.unknown")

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
            return t("server.owned", name=self.name)
        if self.owner:
            return t("server.shared_by", name=self.name, owner=self.owner)
        return t("server.shared", name=self.name)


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
            return t("device.this_pc")
        type_key = {
            "Lokal": "device.type.local",
            "Local": "device.type.local",
            "Remote": "device.type.remote",
            "Sonos": "device.type.sonos",
        }.get(self.device_type)
        dev_type = t(type_key) if type_key else self.device_type
        return f"{self.name} ({dev_type})"


LOCAL_PC_DEVICE = PlayerDevice(
    id="local_pc",
    name="Dieser PC",
    device_type="Lokal",
    is_local_pc=True,
)
