from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

from core.models import TrackInfo


class QtLocalAudioPlayer(QObject):
    """Spielt lokale Audiodateien oder Plex-Stream-URLs direkt über QtMultimedia ab."""

    playback_started = Signal()
    playback_error = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.audio_output = QAudioOutput(self)
        self.audio_output.setVolume(0.9)
        self.player = QMediaPlayer(self)
        self.player.setAudioOutput(self.audio_output)
        self.player.errorOccurred.connect(self._on_error)
        self._paused = False

    @property
    def is_paused(self) -> bool:
        return self._paused

    def _on_error(self, _error, error_string: str):
        if error_string:
            self.playback_error.emit(error_string)

    def play_track(self, track: TrackInfo) -> bool:
        """Stoppt laufende Wiedergabe und startet den übergebenen Track auf dem PC."""
        self.stop()

        if track.source == "local" and track.file_path:
            url = QUrl.fromLocalFile(track.file_path)
        elif track.stream_url:
            url = QUrl(track.stream_url)
        else:
            self.playback_error.emit("Keine abspielbare Quelle (Stream-URL/Dateipfad) vorhanden.")
            return False

        self.player.setSource(url)
        self.player.play()
        self._paused = False
        self.playback_started.emit()
        return True

    def pause(self) -> None:
        """Pausiert die laufende lokale Wiedergabe."""
        self.player.pause()
        self._paused = True

    def resume(self) -> None:
        """Setzt die pausierte lokale Wiedergabe fort."""
        self.player.play()
        self._paused = False

    def stop(self) -> None:
        """Stoppt die Wiedergabe und gibt Dateihandles sauber frei."""
        self._paused = False
        self.player.stop()
        self.player.setSource(QUrl())
