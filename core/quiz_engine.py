import queue
import random
import threading
from dataclasses import dataclass
from typing import Callable, List, Optional

from core.itunes import ITunesClient
from core.metadata_enricher import MetadataEnricher, _terminal_print
from core.models import MusicLibrary, TrackInfo
from core.musicbrainz import MusicBrainzClient
from providers.base import MusicProvider


@dataclass
class QuizCallbacks:
    """Thread-sichere Callback-Schnittstelle zwischen QuizEngine und beliebiger UI."""

    on_log: Callable[[str], None]
    on_status: Callable[[str], None]
    on_queue_changed: Callable[[int], None]
    on_song_ready: Callable[[TrackInfo], None]


class QuizEngine:
    """Steuert Scan, Zufallswiedergabe ohne direkte Wiederholung und Pufferung."""

    def __init__(
        self,
        callbacks: QuizCallbacks,
        musicbrainz_client: Optional[MusicBrainzClient] = None,
        itunes_client: Optional[ITunesClient] = None,
        enricher: Optional[MetadataEnricher] = None,
    ):
        self.callbacks = callbacks
        self.mb_client = musicbrainz_client or MusicBrainzClient()
        self.itunes_client = itunes_client or ITunesClient()
        self.enricher = enricher or MetadataEnricher(self.mb_client, self.itunes_client)
        self.song_queue: "queue.Queue[TrackInfo]" = queue.Queue()
        self.all_tracks: List[TrackInfo] = []
        self.remaining_tracks: List[TrackInfo] = []
        self.current_song: Optional[TrackInfo] = None
        self.queue_size = 3
        self.round_count = 0
        self.stop_event = threading.Event()
        self.stop_event.set()

    def _clear_queue(self) -> None:
        while not self.song_queue.empty():
            try:
                self.song_queue.get_nowait()
            except queue.Empty:
                break

    def _pick_next_track(self) -> Optional[TrackInfo]:
        if not self.all_tracks:
            return None
        if not self.remaining_tracks:
            self.remaining_tracks = list(self.all_tracks)
            random.shuffle(self.remaining_tracks)
        return self.remaining_tracks.pop()

    def start_session(
        self,
        provider: MusicProvider,
        library: MusicLibrary,
        queue_size: int = 3,
        musicbrainz_enabled: bool = False,
        year_lookup_order: str = "itunes_first",
    ) -> None:
        """Startet eine neue Quiz-Runde mit eigenem Stop-Event."""
        self.stop_event.set()
        stop_event = threading.Event()
        self.stop_event = stop_event

        self.queue_size = max(1, queue_size)
        self._clear_queue()
        self.all_tracks = []
        self.remaining_tracks = []
        self.current_song = None
        self.round_count = 0

        self.callbacks.on_queue_changed(0)
        self.callbacks.on_status("Mediathek wird gescannt...")

        threading.Thread(
            target=self._scan_and_preload_loop,
            args=(provider, library, self.queue_size, musicbrainz_enabled, year_lookup_order, stop_event),
            daemon=True,
        ).start()

    def _scan_and_preload_loop(
        self,
        provider: MusicProvider,
        library: MusicLibrary,
        queue_size: int,
        musicbrainz_enabled: bool,
        year_lookup_order: str,
        stop_event: threading.Event,
    ) -> None:
        try:
            self.callbacks.on_log(f"Scanne '{library.title}'...")
            tracks = provider.scan_tracks(library)
            if stop_event.is_set():
                return

            self.all_tracks = tracks
            self.remaining_tracks = list(tracks)
            random.shuffle(self.remaining_tracks)

            if not tracks:
                self.callbacks.on_log(f"Keine Songs in '{library.title}' gefunden.")
                self.callbacks.on_status("Keine Songs in dieser Quelle!")
                return

            self.callbacks.on_log(f"{len(tracks)} Songs bereit.")
            if musicbrainz_enabled:
                order_label = (
                    "iTunes → MusicBrainz"
                    if year_lookup_order == "itunes_first"
                    else "MusicBrainz → iTunes"
                )
                self.callbacks.on_log(f"Online-Originaljahr-Check ({order_label}) ist aktiviert.")
            self.callbacks.on_status("Lade erste Songs in den Puffer...")

            while not stop_event.is_set():
                if self.song_queue.qsize() < queue_size:
                    try:
                        track = self._pick_next_track()
                        if track is None:
                            break
                        track = provider.prepare_track(track)
                        if stop_event.is_set():
                            return

                        if musicbrainz_enabled or track.is_sampler:
                            self.enricher.enrich_track(
                                track,
                                stop_event=stop_event,
                                log_cb=self.callbacks.on_log,
                                update_year=True,
                                update_sampler_metadata=track.is_sampler,
                                order=year_lookup_order,
                            )
                            if stop_event.is_set():
                                return
                        else:
                            origin = "Plex-Server" if track.source == "plex" else "Lokale Audiodatei"
                            yr = str(track.tag_year) if track.tag_year is not None else "unbekannt"
                            _terminal_print(
                                f"'{track.artist} - {track.title}': Daten geladen über {origin} (Metadaten, Jahr: {yr})"
                            )

                        self.song_queue.put(track)
                        self.callbacks.on_queue_changed(self.song_queue.qsize())
                        self.callbacks.on_song_ready(track)
                    except Exception as e:
                        self.callbacks.on_log(f"Preload-Fehler: {e}")
                    stop_event.wait(0.4)
                else:
                    stop_event.wait(1.0)
        except Exception as e:
            if not stop_event.is_set():
                self.callbacks.on_log(f"Fehler beim Starten des Quiz: {e}")
                self.callbacks.on_status("Fehler beim Laden – Details im Protokoll")

    def next_song(self) -> Optional[TrackInfo]:
        """Entnimmt den nächsten vorbereiteten Song aus dem Puffer."""
        if self.song_queue.empty():
            return None
        try:
            track = self.song_queue.get_nowait()
        except queue.Empty:
            return None

        self.current_song = track
        self.round_count += 1
        self.callbacks.on_queue_changed(self.song_queue.qsize())
        return track

    def stop_session(self) -> None:
        """Stoppt den laufenden Preloader sauber."""
        self.stop_event.set()
