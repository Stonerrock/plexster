from typing import Callable, List, Optional, Tuple

from plexapi.myplex import MyPlexAccount, MyPlexPinLogin
from plexapi.server import PlexServer

from core.models import (
    MusicLibrary,
    PlayerDevice,
    PlexServerInfo,
    TrackInfo,
    is_placeholder_album,
    is_placeholder_artist,
    is_sampler_track,
)
from providers.base import MusicProvider


class PlexProvider(MusicProvider):
    """Musikquelle und Remote-Player-Anbindung für den Plex Media Server."""

    def __init__(self):
        self.plex: Optional[PlexServer] = None
        self.account: Optional[MyPlexAccount] = None

    @staticmethod
    def create_pin_login() -> MyPlexPinLogin:
        """Erstellt einen MyPlexPinLogin für den 4-stelligen Code-Login via plex.tv/link."""
        return MyPlexPinLogin(
            headers={
                "X-Plex-Product": "Plexster",
                "X-Plex-Device-Name": "Plexster",
            }
        )

    @staticmethod
    def list_account_servers(token: str) -> List[PlexServerInfo]:
        """Ruft alle eigenen und von Freunden freigegebenen Plex-Server eines Accounts ab."""
        account = MyPlexAccount(token=token)
        servers: List[PlexServerInfo] = []
        for res in account.resources():
            provides = str(getattr(res, "provides", "") or "")
            if "server" not in provides:
                continue
            owned = bool(getattr(res, "owned", False))
            owner = str(getattr(res, "sourceTitle", "") or "").strip()
            servers.append(
                PlexServerInfo(
                    id=str(getattr(res, "clientIdentifier", "") or ""),
                    name=str(getattr(res, "name", "Plex-Server") or "Plex-Server"),
                    owned=owned,
                    owner=owner,
                    raw_obj=res,
                )
            )
        servers.sort(key=lambda s: (0 if s.owned else 1, s.name.lower()))
        return servers

    def connect(self, url: str, token: str) -> str:
        """Verbindet direkt über URL und Token und gibt den Anzeigenamen zurück."""
        self.account = None
        plex = PlexServer(url, token)
        self.plex = plex
        return plex.friendlyName

    def connect_to_server(
        self,
        token: str,
        server_id: str = "",
        server_name: str = "",
        fallback_url: str = "",
        timeout: int = 8,
    ) -> Tuple[str, str]:
        """Verbindet automatisch mit dem gewählten Account-Server (lokal/Internet) oder via URL."""
        self.account = None
        last_error: Optional[Exception] = None

        if (server_id or server_name) and token:
            try:
                account = MyPlexAccount(token=token)
                self.account = account
                matched_res = None
                for res in account.resources():
                    provides = str(getattr(res, "provides", "") or "")
                    if "server" not in provides:
                        continue
                    res_id = str(getattr(res, "clientIdentifier", "") or "")
                    res_name = str(getattr(res, "name", "") or "")
                    if server_id and res_id == server_id:
                        matched_res = res
                        break
                    if not server_id and server_name and res_name == server_name:
                        matched_res = res
                        break
                if matched_res is not None:
                    plex = matched_res.connect(timeout=timeout)
                    self.plex = plex
                    baseurl = str(getattr(plex, "_baseurl", "") or "")
                    return plex.friendlyName, baseurl
                raise RuntimeError(f"Server '{server_name or server_id}' wurde im Account nicht gefunden.")
            except Exception as e:
                last_error = e

        if fallback_url and token:
            plex = PlexServer(fallback_url, token)
            self.plex = plex
            return plex.friendlyName, fallback_url

        if last_error is not None:
            raise last_error
        raise RuntimeError("Bitte per Plex-PIN anmelden oder Server-URL und Token angeben.")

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

    @staticmethod
    def _extract_track_metadata(data: dict) -> tuple[str, str, str, bool]:
        """Ermittelt (artist, album_artist, album, is_sampler) aus Plex-__dict__."""
        album_artist = (data.get("grandparentTitle") or "").strip()
        track_artist = (data.get("originalTitle") or "").strip()

        if track_artist and not is_placeholder_artist(track_artist):
            artist = track_artist
        elif album_artist:
            artist = album_artist
        else:
            artist = "Unbekannt"

        raw_album = (data.get("parentTitle") or "").strip()
        album = "" if is_placeholder_album(raw_album) else raw_album
        sampler = is_sampler_track(album_artist, artist, raw_album)
        return artist, album_artist, album, sampler

    def scan_tracks(self, library: MusicLibrary) -> List[TrackInfo]:
        raw_tracks = library.raw_obj.searchTracks()
        result: List[TrackInfo] = []
        for t in raw_tracks:
            # Direkt aus __dict__ lesen, um PlexAPI-Lazy-Reloads (_reload() pro Track) zu vermeiden
            data = object.__getattribute__(t, "__dict__")
            year = data.get("year")
            try:
                parsed_year = int(year) if year else None
            except (TypeError, ValueError):
                parsed_year = None

            artist, album_artist, album, sampler = self._extract_track_metadata(data)

            result.append(
                TrackInfo(
                    id=str(data.get("ratingKey", id(t))),
                    title=(data.get("title") or "").strip() or "Unbekannt",
                    artist=artist,
                    album=album,
                    album_artist=album_artist,
                    is_sampler=sampler,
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

        data = object.__getattribute__(raw, "__dict__")
        artist, album_artist, album, sampler = self._extract_track_metadata(data)
        track.artist = artist
        track.album_artist = album_artist
        track.album = album
        track.is_sampler = sampler
        track.title = (data.get("title") or "").strip() or track.title or "Unbekannt"

        year = data.get("year")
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

    @staticmethod
    def pause_on_client(device: PlayerDevice) -> None:
        if device.raw_obj is None:
            raise RuntimeError("Ungültiges Abspielgerät.")
        device.raw_obj.pause(mtype="music")

    @staticmethod
    def resume_on_client(device: PlayerDevice) -> None:
        if device.raw_obj is None:
            raise RuntimeError("Ungültiges Abspielgerät.")
        device.raw_obj.play(mtype="music")
