import sys
import threading
from typing import Callable, Optional

from core.itunes import ITunesClient
from core.models import TrackInfo, has_generic_metadata, is_placeholder_artist
from core.musicbrainz import MusicBrainzClient, MusicBrainzMatch


def _terminal_print(message: str) -> None:
    """Gibt Statusmeldungen im Terminal (z. B. VS Code) aus, falls stdout vorhanden ist."""
    if sys.stdout is None:
        return
    try:
        print(f"[Plexster] {message}", flush=True)
    except Exception:
        pass


class MetadataEnricher:
    """Orchestriert Online-Metadatenabfragen (Standard: iTunes -> MusicBrainz -> Tag)."""

    def __init__(
        self,
        mb_client: Optional[MusicBrainzClient] = None,
        itunes_client: Optional[ITunesClient] = None,
    ):
        self.mb_client = mb_client or MusicBrainzClient()
        self.itunes_client = itunes_client or ITunesClient()

    @staticmethod
    def _needs_fallback(
        track: TrackInfo,
        match: Optional[MusicBrainzMatch],
        update_year: bool,
        update_sampler_metadata: bool,
    ) -> bool:
        if match is None:
            return True
        if update_year and match.year is None:
            return True
        if update_sampler_metadata and track.is_sampler:
            if is_placeholder_artist(track.artist) and not match.artist:
                return True
            if not match.album:
                return True
        return False

    def _lookup_provider(
        self,
        provider_name: str,
        track: TrackInfo,
        stop_event: Optional[threading.Event],
        log_cb: Optional[Callable[[str], None]],
    ) -> Optional[MusicBrainzMatch]:
        if provider_name == "itunes":
            return self.itunes_client.lookup_track_info(
                track.artist,
                track.title,
                tag_year=track.tag_year,
                stop_event=stop_event,
                log_cb=log_cb,
            )
        return self.mb_client.lookup_track_info(
            track.artist,
            track.title,
            tag_year=track.tag_year,
            stop_event=stop_event,
            log_cb=log_cb,
        )

    def enrich_track(
        self,
        track: TrackInfo,
        stop_event: Optional[threading.Event] = None,
        log_cb: Optional[Callable[[str], None]] = None,
        update_year: bool = True,
        update_sampler_metadata: bool = True,
        order: str = "itunes_first",
    ) -> TrackInfo:
        """Reichert einen Track gemäß konfigurierter Reihenfolge (Standard: iTunes -> MusicBrainz) an."""
        track_label = f"{track.artist} - {track.title}"
        if has_generic_metadata(track.artist, track.title):
            track.year_source = "tag" if track.tag_year is not None else "unknown"
            msg = (
                f"Online-Prüfung übersprungen (generische Metadaten: '{track_label}') "
                "– nutze lokale Daten."
            )
            if log_cb:
                log_cb(msg)
            _terminal_print(msg)
            return track

        if order == "musicbrainz_first":
            primary_name, secondary_name = "musicbrainz", "itunes"
        else:
            primary_name, secondary_name = "itunes", "musicbrainz"

        primary_match = self._lookup_provider(primary_name, track, stop_event, log_cb)
        if stop_event is not None and stop_event.is_set():
            return track

        chosen_match = primary_match
        used_fallback = False

        if self._needs_fallback(track, primary_match, update_year, update_sampler_metadata):
            secondary_match = self._lookup_provider(secondary_name, track, stop_event, log_cb)
            if stop_event is not None and stop_event.is_set():
                return track

            if secondary_match is not None:
                if chosen_match is None:
                    chosen_match = secondary_match
                    used_fallback = True
                else:
                    if chosen_match.year is None and secondary_match.year is not None:
                        chosen_match = MusicBrainzMatch(
                            year=secondary_match.year,
                            artist=chosen_match.artist or secondary_match.artist,
                            album=chosen_match.album or secondary_match.album,
                            source=secondary_name,
                        )
                        used_fallback = True
                    else:
                        if not chosen_match.artist and secondary_match.artist:
                            chosen_match.artist = secondary_match.artist
                        if not chosen_match.album and secondary_match.album:
                            chosen_match.album = secondary_match.album

        track_label = f"{track.artist} - {track.title}"
        tag_origin = "Plex-Server" if track.source == "plex" else "Lokale Audiodatei"

        if chosen_match is None:
            track.year_source = "tag" if track.tag_year is not None else "unknown"
            year_txt = str(track.tag_year) if track.tag_year is not None else "unbekannt"
            _terminal_print(
                f"'{track_label}': Daten geladen über Lokale Metadaten ({tag_origin}, Jahr: {year_txt})"
            )
            return track

        src = chosen_match.source or primary_name
        notes = []
        service_label = "Apple iTunes Search API" if src == "itunes" else "MusicBrainz API"

        if update_year and chosen_match.year is not None and (
            track.tag_year is None or chosen_match.year < track.tag_year
        ):
            track.original_year = chosen_match.year
            track.year_source = src
            if track.tag_year is not None:
                notes.append(f"Jahr {chosen_match.year} (Tag: {track.tag_year})")
            else:
                notes.append(f"Jahr {chosen_match.year}")
        else:
            track.year_source = "tag" if track.tag_year is not None else "unknown"

        if update_sampler_metadata and track.is_sampler:
            if is_placeholder_artist(track.artist) and chosen_match.artist:
                track.original_artist = chosen_match.artist
                track.metadata_from_musicbrainz = (src == "musicbrainz")
                track.metadata_source = src
                notes.append(f"Band: {chosen_match.artist}")
            if chosen_match.album:
                track.original_album = chosen_match.album
                track.metadata_from_musicbrainz = (src == "musicbrainz")
                track.metadata_source = src
                notes.append(f"Album: {chosen_match.album}")

        if notes:
            if src == "itunes":
                prefix = "iTunes-Fallback" if used_fallback else "iTunes"
            else:
                prefix = "MusicBrainz-Fallback" if used_fallback else "MusicBrainz"
            if log_cb:
                log_cb(f"{prefix}: '{track.title}' → " + ", ".join(notes))
            _terminal_print(
                f"'{track_label}': " + ", ".join(notes) + f" geladen über {service_label}"
            )
        else:
            year_txt = str(track.tag_year) if track.tag_year is not None else "unbekannt"
            _terminal_print(
                f"'{track_label}': Daten geladen über Lokale Metadaten ({tag_origin}, Jahr: {year_txt}) "
                f"[geprüft via {service_label}]"
            )

        return track
