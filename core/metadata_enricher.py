import threading
from typing import Callable, Optional

from core.itunes import ITunesClient
from core.models import TrackInfo, is_placeholder_artist
from core.musicbrainz import MusicBrainzClient, MusicBrainzMatch


class MetadataEnricher:
    """Fragt zuerst MusicBrainz ab und nutzt bei Fehler/Cooldown/Fehltreffer iTunes als Fallback."""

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
        mb_match: Optional[MusicBrainzMatch],
        update_year: bool,
        update_sampler_metadata: bool,
    ) -> bool:
        if mb_match is None:
            return True
        if update_year and mb_match.year is None:
            return True
        if update_sampler_metadata and track.is_sampler:
            if is_placeholder_artist(track.artist) and not mb_match.artist:
                return True
            if not mb_match.album:
                return True
        return False

    def enrich_track(
        self,
        track: TrackInfo,
        stop_event: Optional[threading.Event] = None,
        log_cb: Optional[Callable[[str], None]] = None,
        update_year: bool = True,
        update_sampler_metadata: bool = True,
    ) -> TrackInfo:
        """Reichert einen Track über MusicBrainz (primär) und iTunes (Fallback) an."""
        mb_match = self.mb_client.lookup_track_info(
            track.artist,
            track.title,
            tag_year=track.tag_year,
            stop_event=stop_event,
            log_cb=log_cb,
        )
        if stop_event is not None and stop_event.is_set():
            return track

        chosen_match = mb_match
        if self._needs_fallback(track, mb_match, update_year, update_sampler_metadata):
            itunes_match = self.itunes_client.lookup_track_info(
                track.artist,
                track.title,
                tag_year=track.tag_year,
                stop_event=stop_event,
                log_cb=log_cb,
            )
            if stop_event is not None and stop_event.is_set():
                return track

            if itunes_match is not None:
                if chosen_match is None:
                    chosen_match = itunes_match
                else:
                    # Fehlende Felder ergänzen, ohne bereits gefundene MusicBrainz-Werte zu verlieren
                    if chosen_match.year is None and itunes_match.year is not None:
                        chosen_match = MusicBrainzMatch(
                            year=itunes_match.year,
                            artist=chosen_match.artist or itunes_match.artist,
                            album=chosen_match.album or itunes_match.album,
                            source="itunes",
                        )
                    else:
                        if not chosen_match.artist and itunes_match.artist:
                            chosen_match.artist = itunes_match.artist
                        if not chosen_match.album and itunes_match.album:
                            chosen_match.album = itunes_match.album

        if chosen_match is None:
            track.year_source = "tag" if track.tag_year is not None else "unknown"
            return track

        src = chosen_match.source or "musicbrainz"
        notes = []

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

        if notes and log_cb:
            prefix = "iTunes-Fallback" if src == "itunes" else "MusicBrainz"
            log_cb(f"{prefix}: '{track.title}' → " + ", ".join(notes))

        return track
