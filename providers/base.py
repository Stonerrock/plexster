from abc import ABC, abstractmethod
from typing import List

from core.models import MusicLibrary, TrackInfo


class MusicProvider(ABC):
    """Abstrakte Schnittstelle für Musikquellen (Plex, lokaler Ordner, etc.)."""

    @abstractmethod
    def scan_tracks(self, library: MusicLibrary) -> List[TrackInfo]:
        """Liest alle verfügbaren Tracks einer Mediathek bzw. eines Ordners."""

    @abstractmethod
    def prepare_track(self, track: TrackInfo) -> TrackInfo:
        """Lädt vor der Wiedergabe vollständige Metadaten und Stream-/Dateiquelle."""
