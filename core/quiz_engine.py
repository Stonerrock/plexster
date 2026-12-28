import queue
import random
import threading
from dataclasses import dataclass
from typing import Callable, List, Optional

from core.i18n import t
from core.itunes import ITunesClient
from core.metadata_enricher import MetadataEnricher, _terminal_print
from core.models import MusicLibrary, TrackInfo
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
        itunes_client: Optional[ITunesClient] = None,
        enricher: Optional[MetadataEnricher] = None,
    ):
        self.callbacks = callbacks
        self.itunes_client = itunes_client or ITunesClient()
        self.enricher = enricher or MetadataEnricher(self.itunes_client)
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
        online_check_enabled: bool = False,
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
        self.callbacks.on_status(t("game.status.scanning"))

        threading.Thread(
            target=self._scan_and_preload_loop,
            args=(provider, library, self.queue_size, online_check_enabled, stop_event),
            daemon=True,
        ).start()

    def _scan_and_preload_loop(
        self,
        provider: MusicProvider,
        library: MusicLibrary,
        queue_size: int,
        online_check_enabled: bool,
        stop_event: threading.Event,
    ) -> None:
        try:
            self.callbacks.on_log(t("log.scanning", title=library.title))
            tracks = provider.scan_tracks(library)
            if stop_event.is_set():
                return

            self.all_tracks = tracks
            self.remaining_tracks = list(tracks)
            random.shuffle(self.remaining_tracks)

            if not tracks:
                self.callbacks.on_log(t("log.no_songs", title=library.title))
                self.callbacks.on_status(t("game.status.no_songs"))
                return

            self.callbacks.on_log(t("log.songs_ready", count=len(tracks)))
            if online_check_enabled:
                self.callbacks.on_log(t("log.online_check_active"))
            self.callbacks.on_status(t("game.status.buffering"))

            while not stop_event.is_set():
                if self.song_queue.qsize() < queue_size:
                    try:
                        track = self._pick_next_track()
                        if track is None:
                            break
                        track = provider.prepare_track(track)
                        if stop_event.is_set():
                            return

                        # Echtes Opt-in: ohne aktiven Haken keinerlei externe API-Abfragen
                        if online_check_enabled:
                            self.enricher.enrich_track(
                                track,
                                stop_event=stop_event,
                                log_cb=self.callbacks.on_log,
                                update_year=True,
                                update_sampler_metadata=track.is_sampler,
                            )
                            if stop_event.is_set():
                                return
                        else:
                            origin = t("enrich.origin_plex") if track.source == "plex" else t("enrich.origin_local")
                            yr = str(track.tag_year) if track.tag_year is not None else t("common.unknown_year")
                            _terminal_print(
                                t(
                                    "enrich.terminal_direct",
                                    label=f"{track.artist} - {track.title}",
                                    origin=origin,
                                    year=yr,
                                )
                            )

                        self.song_queue.put(track)
                        self.callbacks.on_queue_changed(self.song_queue.qsize())
                        self.callbacks.on_song_ready(track)
                    except Exception as e:
                        self.callbacks.on_log(t("log.preload_error", error=e))
                    stop_event.wait(0.4)
                else:
                    stop_event.wait(1.0)
        except Exception as e:
            if not stop_event.is_set():
                self.callbacks.on_log(t("log.quiz_start_error", error=e))
                self.callbacks.on_status(t("game.status.load_error"))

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
