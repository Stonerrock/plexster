import sys
import threading
from typing import Callable, Optional

from core.i18n import t
from core.itunes import ITunesClient
from core.models import TrackInfo, has_generic_metadata, is_placeholder_artist


def _terminal_print(message: str) -> None:
    """Gibt Statusmeldungen im Terminal (z. B. VS Code) aus, falls stdout vorhanden ist."""
    if sys.stdout is None:
        return
    try:
        print(f"[Plexster] {message}", flush=True)
    except Exception:
        pass


class MetadataEnricher:
    """Optionale Online-Metadatenabfrage über die Apple iTunes Search API."""

    def __init__(self, itunes_client: Optional[ITunesClient] = None):
        self.itunes_client = itunes_client or ITunesClient()

    def enrich_track(
        self,
        track: TrackInfo,
        stop_event: Optional[threading.Event] = None,
        log_cb: Optional[Callable[[str], None]] = None,
        update_year: bool = True,
        update_sampler_metadata: bool = True,
    ) -> TrackInfo:
        """Reichert einen Track optional über die Apple iTunes Search API an."""
        track_label = f"{track.artist} - {track.title}"
        if has_generic_metadata(track.artist, track.title):
            track.year_source = "tag" if track.tag_year is not None else "unknown"
            msg = t("enrich.generic_skipped", label=track_label)
            if log_cb:
                log_cb(msg)
            _terminal_print(msg)
            return track

        match = self.itunes_client.lookup_track_info(
            track.artist,
            track.title,
            tag_year=track.tag_year,
            stop_event=stop_event,
            log_cb=log_cb,
        )
        if stop_event is not None and stop_event.is_set():
            return track

        tag_origin = t("enrich.origin_plex") if track.source == "plex" else t("enrich.origin_local")
        if match is None:
            track.year_source = "tag" if track.tag_year is not None else "unknown"
            year_txt = str(track.tag_year) if track.tag_year is not None else t("common.unknown_year")
            _terminal_print(t("enrich.terminal_local", label=track_label, origin=tag_origin, year=year_txt))
            return track

        notes = []
        service_label = t("enrich.service_itunes")

        if update_year and match.year is not None and (
            track.tag_year is None or match.year < track.tag_year
        ):
            track.original_year = match.year
            track.year_source = "itunes"
            if track.tag_year is not None:
                notes.append(t("enrich.note_year_diff", year=match.year, tag_year=track.tag_year))
            else:
                notes.append(t("enrich.note_year", year=match.year))
        else:
            track.year_source = "tag" if track.tag_year is not None else "unknown"

        if update_sampler_metadata and track.is_sampler:
            if is_placeholder_artist(track.artist) and match.artist:
                track.original_artist = match.artist
                track.metadata_source = "itunes"
                notes.append(t("enrich.note_artist", artist=match.artist))
            if match.album:
                track.original_album = match.album
                track.metadata_source = "itunes"
                notes.append(t("enrich.note_album", album=match.album))

        if notes:
            prefix = t("enrich.prefix_itunes")
            notes_str = ", ".join(notes)
            if log_cb:
                log_cb(f"{prefix}: '{track.title}' → {notes_str}")
            _terminal_print(
                t("enrich.terminal_loaded", label=track_label, notes=notes_str, service=service_label)
            )
        else:
            year_txt = str(track.tag_year) if track.tag_year is not None else t("common.unknown_year")
            _terminal_print(
                t(
                    "enrich.terminal_local_checked",
                    label=track_label,
                    origin=tag_origin,
                    year=year_txt,
                    service=service_label,
                )
            )

        return track
