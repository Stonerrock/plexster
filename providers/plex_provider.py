from typing import Callable, List, Optional

from plexapi.myplex import MyPlexAccount
from plexapi.server import PlexServer

from core.models import MusicLibrary, PlayerDevice, TrackInfo
from providers.base import MusicProvider


class PlexProvider(MusicProvider):
    """Musikquelle und Remote-Player-Anbindung für den Plex Media Server."""

    def __init__(self):
        self.plex: Optional[PlexServer] = None
        self.account: Optional[MyPlexAccount] = None

    def connect(self, url: str, token: str) -> str:
        """Verbindet mit dem Plex-Server und gibt dessen Anzeigenamen zurück."""
        self.account = None
        plex = PlexServer(url, token)
        self.plex = plex
        return plex.friendlyName

    def disconnect(self) -> None:
        self.plex = None
        self.account = None

    def get_music_libraries(self) -> List[MusicLibrary]:
        if not self.plex:
            return []
        sections = [s for s in self.plex.library.sections() if s.type == "artist"]
        return [
            MusicLibrary(id=str(s.key), title=s.title, raw_obj=s)
            for s in sections
        ]

    def get_clients(
        self,
        token: str,
        log_cb: Optional[Callable[[str], None]] = None,
    ) -> List[PlayerDevice]:
        devices: List[PlayerDevice] = []
        ids = set()

        if not self.account and token:
            try:
                self.account = MyPlexAccount(None, None, token)
            except Exception as e:
                if log_cb:
                    log_cb(f"Hinweis (MyPlex-Konto): {e}")

        if self.account:
            try:
                for speaker in self.account.sonos_speakers():
                    dev_id = str(getattr(speaker, "machineIdentifier", speaker.title))
                    devices.append(
                        PlayerDevice(
                            id=dev_id,
                            name=speaker.title,
                            device_type="Sonos",
                            raw_obj=speaker,
                        )
                    )
            except Exception as e:
                if log_cb:
                    log_cb(f"Hinweis (Sonos-Suche): {e}")

            try:
                for res in self.account.resources():
                    if "player" in res.provides:
                        try:
                            conn = res.connect()
                            devices.append(
                                PlayerDevice(
                                    id=str(res.clientIdentifier),
                                    name=res.name,
                                    device_type="Remote",
                                    raw_obj=conn,
                                )
                            )
                            ids.add(res.clientIdentifier)
                        except Exception:
                            pass
            except Exception as e:
                if log_cb:
                    log_cb(f"Hinweis (Remote-Player): {e}")

        if self.plex:
            for client in self.plex.clients():
                if client.machineIdentifier not in ids:
                    devices.append(
                        PlayerDevice(
                            id=str(client.machineIdentifier),
                            name=client.title,
                            device_type="Lokal",
                            raw_obj=client,
                        )
                    )

        return devices

    def scan_tracks(self, library: MusicLibrary) -> List[TrackInfo]:
        raw_tracks = library.raw_obj.searchTracks()
        result: List[TrackInfo] = []
        for t in raw_tracks:
            year = getattr(t, "year", None)
            try:
                parsed_year = int(year) if year else None
            except (TypeError, ValueError):
                parsed_year = None

            result.append(
                TrackInfo(
                    id=str(getattr(t, "ratingKey", id(t))),
                    title=getattr(t, "title", None) or "Unbekannt",
                    artist=getattr(t, "grandparentTitle", None) or "Unbekannt",
                    album=getattr(t, "parentTitle", None) or "",
                    tag_year=parsed_year,
                    year_source="tag" if parsed_year is not None else "unknown",
                    source="plex",
                    raw_obj=t,
                )
            )
        return result

    def prepare_track(self, track: TrackInfo) -> TrackInfo:
        raw = track.raw_obj
        if raw is None:
            return track

        raw.reload()

        track.artist = getattr(raw, "grandparentTitle", None) or track.artist or "Unbekannt"
        track.title = getattr(raw, "title", None) or track.title or "Unbekannt"
        track.album = getattr(raw, "parentTitle", None) or track.album or ""

        year = getattr(raw, "year", None)
        if not year:
            try:
                year = raw.album().year
            except Exception:
                year = None
        try:
            track.tag_year = int(year) if year else None
        except (TypeError, ValueError):
            track.tag_year = None

        track.year_source = "tag" if track.tag_year is not None else "unknown"

        try:
            track.stream_url = raw.getStreamURL()
        except Exception:
            track.stream_url = None

        return track

    @staticmethod
    def play_on_client(device: PlayerDevice, track: TrackInfo) -> None:
        if device.raw_obj is None or track.raw_obj is None:
            raise RuntimeError("Ungültiges Abspielgerät oder Track-Objekt.")
        device.raw_obj.playMedia(track.raw_obj)
