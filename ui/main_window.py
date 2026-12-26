import os
import sys
import threading
from datetime import datetime
from typing import List, Optional

from PySide6.QtCore import QTimer, Signal, Slot
from PySide6.QtWidgets import QApplication, QMainWindow, QStackedWidget

from core.config import AppConfig, load_config, save_config
from core.models import LOCAL_PC_DEVICE, MusicLibrary, PlayerDevice
from core.quiz_engine import QuizCallbacks, QuizEngine
from providers.local_provider import LocalFolderProvider
from providers.plex_provider import PlexProvider
from ui.game_page import GamePage
from ui.local_player import QtLocalAudioPlayer
from ui.settings_dialog import PlexSettingsDialog
from ui.settings_page import SettingsPage
from ui.theme import APP_STYLESHEET, create_app_icon


class PlexsterApp(QMainWindow):
    """Hauptfenster, das UI, Einstellungs-Dialog, Player-Ausgabe und QuizEngine verbindet."""

    debug_signal = Signal(str)
    clients_loaded_signal = Signal(list)
    libraries_loaded_signal = Signal(list)
    song_ready_signal = Signal(object)
    status_signal = Signal(str)
    queue_update_signal = Signal(int)
    connection_state_signal = Signal(str, str)
    plex_connect_failed_signal = Signal()

    def __init__(self, auto_connect: bool = True):
        super().__init__()
        self.cfg = AppConfig()
        self.plex_provider = PlexProvider()
        self.local_provider = LocalFolderProvider()
        self.local_player = QtLocalAudioPlayer(self)

        callbacks = QuizCallbacks(
            on_log=self.debug_signal.emit,
            on_status=self.status_signal.emit,
            on_queue_changed=self.queue_update_signal.emit,
            on_song_ready=self.song_ready_signal.emit,
        )
        self.quiz_engine = QuizEngine(callbacks=callbacks)
        self._plex_connected = False
        self._restoring_config = False
        self._is_paused = False
        self._active_playback_device: Optional[PlayerDevice] = None

        self.stack = QStackedWidget()
        self.settings_page = SettingsPage()
        self.game_page = GamePage(queue_size=self.cfg.queue_size)
        self.stack.addWidget(self.settings_page)
        self.stack.addWidget(self.game_page)
        self.setCentralWidget(self.stack)

        self.setWindowTitle("Plexster – Musik-Quiz")
        self.setWindowIcon(create_app_icon())
        self.resize(620, 740)
        self.setMinimumSize(520, 620)

        self._populate_client_list([])
        self._setup_connections()
        self._apply_loaded_config()

        if (
            auto_connect
            and self.cfg.plex_enabled
            and self.cfg.source_mode == "plex"
            and self.cfg.token
            and (self.cfg.plex_server_id or self.cfg.url)
        ):
            QTimer.singleShot(0, self.connect_to_plex)

    def _setup_connections(self):
        self.settings_page.open_settings_requested.connect(self.open_settings_dialog)
        self.settings_page.connect_btn.clicked.connect(self.on_connect_button_clicked)
        self.settings_page.refresh_btn.clicked.connect(self.load_resources_parallel)
        self.settings_page.start_quiz.connect(self.start_game_logic)

        self.settings_page.source_mode_changed.connect(self._on_source_mode_changed)
        self.settings_page.local_folder_changed.connect(self._on_local_folder_changed)
        self.settings_page.musicbrainz_toggled.connect(self._on_musicbrainz_toggled)

        self.settings_page.client_combo.currentIndexChanged.connect(self.check_start_readiness)
        self.settings_page.library_combo.currentIndexChanged.connect(self.check_start_readiness)

        self.game_page.back_to_settings.connect(self.stop_game_and_return)
        self.game_page.next_song_btn.clicked.connect(self.play_next_song)
        self.game_page.pause_btn.clicked.connect(self.toggle_pause)
        self.game_page.reveal_btn.clicked.connect(self.reveal_song)

        self.local_player.playback_error.connect(self._on_local_playback_error)

        self.debug_signal.connect(self.log_debug)
        self.clients_loaded_signal.connect(self.update_client_list)
        self.libraries_loaded_signal.connect(self.update_library_list)
        self.song_ready_signal.connect(self.on_song_added_to_queue)
        self.status_signal.connect(self.game_page.info_label.setText)
        self.queue_update_signal.connect(self.update_queue_ui)
        self.connection_state_signal.connect(self._on_connection_state_changed)
        self.plex_connect_failed_signal.connect(self._on_plex_connect_failed)

    def log_debug(self, msg: str):
        ts = datetime.now().strftime("%H:%M:%S")
        self.settings_page.debug_output.append(f"[{ts}] {msg}")

    def _apply_loaded_config(self):
        self._restoring_config = True
        cfg, err = load_config()
        if err:
            self.log_debug(err)
        self.cfg = cfg

        self.game_page.queue_size = cfg.queue_size
        self.game_page.queue_label.setText(f"Puffer: 0/{cfg.queue_size}")

        self.settings_page.folder_input.setText(cfg.local_folder)
        self.settings_page.musicbrainz_checkbox.setChecked(cfg.musicbrainz_enabled)
        self.settings_page.set_plex_enabled(cfg.plex_enabled)
        if cfg.plex_enabled:
            self.settings_page.set_source_mode(cfg.source_mode, emit_signal=False)
        else:
            self.settings_page.client_combo.setCurrentIndex(0)
        self._update_plex_summary()
        self._update_status_pill_for_mode()
        self._restoring_config = False
        self.check_start_readiness()

    def _persist_config(self):
        if self._restoring_config:
            return
        self.cfg.source_mode = self.settings_page.current_source_mode()
        self.cfg.local_folder = self.settings_page.folder_input.text().strip()
        self.cfg.musicbrainz_enabled = self.settings_page.musicbrainz_checkbox.isChecked()
        err = save_config(self.cfg)
        if err:
            self.debug_signal.emit(err)

    def _update_plex_summary(self):
        if not self.cfg.plex_enabled:
            return
        if self._plex_connected and self.plex_provider.plex:
            mode_hint = (
                "Plex-Account"
                if self.cfg.plex_server_id
                else self.cfg.url
            )
            self.settings_page.set_plex_summary(
                f"Verbunden mit {self.plex_provider.plex.friendlyName}  ({mode_hint})"
            )
        elif self.cfg.token and self.cfg.plex_server_id:
            self.settings_page.set_plex_summary(
                f"Account-Server: {self.cfg.plex_server_name or self.cfg.plex_server_id}"
            )
        elif self.cfg.url and self.cfg.token:
            self.settings_page.set_plex_summary(f"Server: {self.cfg.url}")
        else:
            self.settings_page.set_plex_summary(
                "Plex-PIN-Login oder Zugangsdaten in den Einstellungen konfigurieren."
            )

    def _has_valid_plex_credentials(self) -> bool:
        return bool(self.cfg.token.strip()) and bool(
            self.cfg.plex_server_id.strip() or self.cfg.url.strip()
        )

    @Slot(str, str)
    def _on_connection_state_changed(self, state: str, text: str):
        self.settings_page.set_plex_button_state(state)
        if self.settings_page.current_source_mode() == "plex":
            self.settings_page.set_connection_state(state, text)

    def on_connect_button_clicked(self):
        state = self.settings_page.plex_button_state()
        if state == "error":
            self.open_settings_dialog()
        elif state == "connected":
            self.load_resources_parallel()
        else:
            self.connect_to_plex()

    def _update_status_pill_for_mode(self):
        mode = self.settings_page.current_source_mode()
        if self._plex_connected and self.plex_provider.plex:
            self.settings_page.set_plex_button_state("connected")
        elif self._has_valid_plex_credentials():
            self.settings_page.set_plex_button_state("idle")
        else:
            self.settings_page.set_plex_button_state("error")

        if mode == "local":
            folder = self.settings_page.folder_input.text().strip()
            if folder and os.path.isdir(folder):
                folder_name = os.path.basename(os.path.normpath(folder)) or folder
                self.settings_page.set_connection_state("connected", f"Ordner: {folder_name}")
            else:
                self.settings_page.set_connection_state("idle", "Kein Ordner gewählt")
        else:
            if self._plex_connected and self.plex_provider.plex:
                self.settings_page.set_connection_state(
                    "connected", f"Verbunden: {self.plex_provider.plex.friendlyName}"
                )
            elif self._has_valid_plex_credentials():
                self.settings_page.set_connection_state("idle", "Nicht verbunden")
            else:
                self.settings_page.set_connection_state("error", "Einstellungen prüfen")

    def open_settings_dialog(self):
        dialog = PlexSettingsDialog(
            plex_enabled=self.cfg.plex_enabled,
            url=self.cfg.url,
            token=self.cfg.token,
            server_id=self.cfg.plex_server_id,
            server_name=self.cfg.plex_server_name,
            year_lookup_order=self.cfg.year_lookup_order,
            parent=self,
        )
        if dialog.exec() != PlexSettingsDialog.Accepted:
            return

        plex_enabled, url, token, server_id, server_name, year_lookup_order = dialog.get_values()
        creds_changed = (
            (url != self.cfg.url)
            or (token != self.cfg.token)
            or (server_id != self.cfg.plex_server_id)
        )
        was_enabled = self.cfg.plex_enabled

        self.cfg.plex_enabled = plex_enabled
        self.cfg.url = url
        self.cfg.token = token
        self.cfg.plex_server_id = server_id
        self.cfg.plex_server_name = server_name
        self.cfg.year_lookup_order = year_lookup_order

        if not plex_enabled:
            self._plex_connected = False
            self.plex_provider.disconnect()
            self.settings_page.library_combo.clear()
            self._populate_client_list([])
            self.settings_page.set_plex_enabled(False)
            self.settings_page.client_combo.setCurrentIndex(0)
            self.log_debug("Plex Media Server wurde deaktiviert (nur lokaler Modus).")
        else:
            self.settings_page.set_plex_enabled(True)
            if not was_enabled:
                self.log_debug("Plex Media Server wurde aktiviert.")
            self._update_plex_summary()
            if (creds_changed or not self._plex_connected) and self.settings_page.current_source_mode() == "plex":
                if token and (server_id or url):
                    self.connect_to_plex()

        self._update_status_pill_for_mode()
        self.check_start_readiness()
        self._persist_config()

    def _populate_client_list(self, remote_devices: List[PlayerDevice]):
        """Befüllt das Dropdown und hält 'Dieser PC (Lokal)' immer an Index 0."""
        prev_device = self.settings_page.client_combo.currentData()
        prev_id = prev_device.id if isinstance(prev_device, PlayerDevice) else LOCAL_PC_DEVICE.id

        all_devices = [LOCAL_PC_DEVICE] + list(remote_devices)
        self.settings_page.client_combo.blockSignals(True)
        self.settings_page.client_combo.clear()
        restore_idx = 0
        for idx, dev in enumerate(all_devices):
            self.settings_page.client_combo.addItem(dev.label, dev)
            if dev.id == prev_id and self.settings_page.current_source_mode() == "plex":
                restore_idx = idx
        self.settings_page.client_combo.setCurrentIndex(restore_idx)
        self.settings_page.client_combo.blockSignals(False)

    def _on_source_mode_changed(self, mode: str):
        if mode == "local":
            self.settings_page.client_combo.setCurrentIndex(0)
        self._update_status_pill_for_mode()
        self._update_plex_summary()
        self.check_start_readiness()
        self._persist_config()

    def _on_local_folder_changed(self, folder: str):
        self.log_debug(f"Lokaler Ordner gewählt: {folder}")
        self._update_status_pill_for_mode()
        self.check_start_readiness()
        self._persist_config()

    def _on_musicbrainz_toggled(self, checked: bool):
        state = "aktiviert" if checked else "deaktiviert"
        order_label = (
            "iTunes → MusicBrainz"
            if self.cfg.year_lookup_order == "itunes_first"
            else "MusicBrainz → iTunes"
        )
        self.log_debug(f"Online-Originaljahr-Check ({order_label}) {state}.")
        self._persist_config()

    def _set_plex_loading(self, loading: bool):
        self.settings_page.set_libraries_loading(loading)
        self.settings_page.set_clients_loading(loading)

    @Slot()
    def _on_plex_connect_failed(self):
        self._set_plex_loading(False)
        self._update_plex_summary()
        self.check_start_readiness()

    def connect_to_plex(self):
        if not self.cfg.plex_enabled:
            return
        url = self.cfg.url.strip()
        token = self.cfg.token.strip()
        server_id = self.cfg.plex_server_id.strip()
        server_name_cfg = self.cfg.plex_server_name.strip()

        if not token or (not server_id and not url):
            self.connection_state_signal.emit("error", "Einstellungen prüfen")
            self.debug_signal.emit(
                "Bitte per Plex-PIN anmelden oder Server-URL und Token in den Einstellungen hinterlegen."
            )
            return

        self._plex_connected = False
        self.settings_page.library_combo.clear()
        self._set_plex_loading(True)
        self.check_start_readiness()
        self.connection_state_signal.emit("connecting", "Verbinde …")

        def task():
            try:
                self.debug_signal.emit("Verbinde mit Plex-Server...")
                server_name, used_url = self.plex_provider.connect_to_server(
                    token=token,
                    server_id=server_id,
                    server_name=server_name_cfg,
                    fallback_url=url,
                )
                self._plex_connected = True
                self.connection_state_signal.emit("connected", f"Verbunden: {server_name}")
                hint = "Account" if server_id else used_url
                self.debug_signal.emit(f"Verbunden mit '{server_name}' ({hint}).")
                self._start_resource_threads()
            except Exception as e:
                self._plex_connected = False
                self.plex_provider.disconnect()
                self.connection_state_signal.emit("error", "Verbindung fehlgeschlagen")
                self.debug_signal.emit(f"Verbindungsfehler: {e}")
                self.plex_connect_failed_signal.emit()

        threading.Thread(target=task, daemon=True).start()

    def _start_resource_threads(self):
        threading.Thread(target=self._load_libraries_task, daemon=True).start()
        threading.Thread(target=self._load_clients_task, daemon=True).start()

    def load_resources_parallel(self):
        if not self._plex_connected or not self.cfg.plex_enabled:
            return
        self.settings_page.library_combo.clear()
        self._set_plex_loading(True)
        self.check_start_readiness()
        self._start_resource_threads()

    def _load_libraries_task(self):
        try:
            self.debug_signal.emit("Suche Musik-Mediatheken...")
            libs = self.plex_provider.get_music_libraries()
            self.libraries_loaded_signal.emit(libs)
        except Exception as e:
            self.debug_signal.emit(f"Fehler beim Laden der Mediatheken: {e}")
            self.libraries_loaded_signal.emit([])

    def _load_clients_task(self):
        token = self.cfg.token.strip()
        try:
            self.debug_signal.emit("Suche Abspielgeräte...")
            devices = self.plex_provider.get_clients(token, log_cb=self.debug_signal.emit)
            self.debug_signal.emit(f"{len(devices)} Plex-Abspielgerät(e) gefunden (+ Dieser PC).")
            self.clients_loaded_signal.emit(devices)
        except Exception as e:
            self.debug_signal.emit(f"Player-Fehler: {e}")
            self.clients_loaded_signal.emit([])

    @Slot(list)
    def update_library_list(self, libraries: List[MusicLibrary]):
        self.settings_page.library_combo.clear()
        for lib in libraries:
            self.settings_page.library_combo.addItem(lib.title, lib)
        if libraries:
            self.settings_page.library_combo.setCurrentIndex(0)
        self.settings_page.set_libraries_loading(False)
        self._update_plex_summary()
        self.debug_signal.emit(f"{len(libraries)} Musik-Mediathek(en) gefunden.")
        self.check_start_readiness()

    @Slot(list)
    def update_client_list(self, devices: List[PlayerDevice]):
        self._populate_client_list(devices)
        if self.settings_page.current_source_mode() == "local":
            self.settings_page.client_combo.setCurrentIndex(0)
        self.settings_page.set_clients_loading(False)
        self.settings_page.refresh_btn.setEnabled(
            self._plex_connected
            and not self.settings_page._libraries_loading
            and not self.settings_page._clients_loading
        )
        self.check_start_readiness()

    def check_start_readiness(self):
        mode = self.settings_page.current_source_mode()
        if mode == "local":
            folder = self.settings_page.folder_input.text().strip()
            ready = bool(folder) and os.path.isdir(folder)
        else:
            ready = (
                self.cfg.plex_enabled
                and self._plex_connected
                and not self.settings_page._libraries_loading
                and not self.settings_page._clients_loading
                and self.settings_page.library_combo.currentIndex() >= 0
                and self.settings_page.client_combo.currentIndex() >= 0
            )
        self.settings_page.start_btn.setEnabled(ready)

    def start_game_logic(self):
        mode = self.settings_page.current_source_mode()
        mb_enabled = self.settings_page.musicbrainz_checkbox.isChecked()
        self._persist_config()

        if mode == "local":
            folder = self.settings_page.folder_input.text().strip()
            if not folder or not os.path.isdir(folder):
                self.debug_signal.emit("Bitte einen gültigen lokalen Musik-Ordner auswählen.")
                return
            folder_name = os.path.basename(os.path.normpath(folder)) or folder
            library = MusicLibrary(id=folder, title=folder_name)
            provider = self.local_provider
            device = LOCAL_PC_DEVICE
        else:
            library = self.settings_page.library_combo.currentData()
            device = self.settings_page.client_combo.currentData()
            if not isinstance(library, MusicLibrary) or not isinstance(device, PlayerDevice):
                self.debug_signal.emit("Bitte gültige Mediathek und Abspielgerät auswählen.")
                return
            provider = self.plex_provider

        self.local_player.stop()
        self._is_paused = False
        self._active_playback_device = device
        self.game_page.set_paused(False)
        self.game_page.pause_btn.setEnabled(False)
        self.game_page.round_label.setText("Runde 0")
        self.game_page.player_info.setText(
            f"Ausgabe: {device.label}  •  Quelle: {library.title}"
        )
        self.game_page.next_song_btn.setEnabled(False)
        self.game_page.reveal_btn.setEnabled(False)
        self.game_page.show_idle_card()
        self.stack.setCurrentIndex(1)

        self.quiz_engine.start_session(
            provider=provider,
            library=library,
            queue_size=self.cfg.queue_size,
            musicbrainz_enabled=mb_enabled,
            year_lookup_order=self.cfg.year_lookup_order,
        )

    @Slot(int)
    def update_queue_ui(self, count: int):
        self.game_page.queue_label.setText(f"Puffer: {count}/{self.cfg.queue_size}")
        self.game_page.queue_label.setObjectName("badgeReady" if count > 0 else "badge")
        style = self.game_page.queue_label.style()
        style.unpolish(self.game_page.queue_label)
        style.polish(self.game_page.queue_label)

        if count > 0 and self.game_page.info_label.text() == "Lade erste Songs in den Puffer...":
            self.game_page.info_label.setText("Bereit für den ersten Song!")
        if self.stack.currentIndex() == 1:
            self.game_page.next_song_btn.setEnabled(count > 0)

    @Slot(object)
    def on_song_added_to_queue(self, _track):
        if self.stack.currentIndex() == 1:
            self.game_page.next_song_btn.setEnabled(not self.quiz_engine.song_queue.empty())

    def play_next_song(self):
        self.local_player.stop()

        track = self.quiz_engine.next_song()
        if track is None:
            self.status_signal.emit("Warte auf Songs im Puffer...")
            return

        if self.settings_page.current_source_mode() == "local":
            device = LOCAL_PC_DEVICE
        else:
            device = self.settings_page.client_combo.currentData() or LOCAL_PC_DEVICE

        self._active_playback_device = device
        self._is_paused = False
        self.game_page.set_paused(False)
        self.game_page.pause_btn.setEnabled(True)

        self.game_page.round_label.setText(f"Runde {self.quiz_engine.round_count}")
        self.game_page.next_song_btn.setEnabled(not self.quiz_engine.song_queue.empty())
        self.game_page.reveal_btn.setEnabled(True)
        self.game_page.info_label.setText("Starte Wiedergabe...")
        self.game_page.show_mystery_card()

        if device.is_local_pc:
            started = self.local_player.play_track(track)
            if started:
                self.status_signal.emit("♪ Song läuft auf diesem PC...")
        else:
            def task():
                try:
                    self.plex_provider.play_on_client(device, track)
                    self.status_signal.emit("♪ Song läuft...")
                except Exception as e:
                    self.debug_signal.emit(f"Abspielfehler: {e}")
                    self.status_signal.emit("Abspielfehler – Details im Protokoll")

            threading.Thread(target=task, daemon=True).start()

    def toggle_pause(self):
        if self.quiz_engine.current_song is None:
            return
        device = self._active_playback_device
        if device is None:
            return

        if not self._is_paused:
            self._is_paused = True
            self.game_page.set_paused(True)
            if device.is_local_pc:
                self.local_player.pause()
                self.status_signal.emit("⏸ Pausiert")
            else:
                def task():
                    try:
                        self.plex_provider.pause_on_client(device)
                        self.status_signal.emit("⏸ Pausiert")
                    except Exception as e:
                        self.debug_signal.emit(f"Pause-Fehler: {e}")
                        self.status_signal.emit("Pause fehlgeschlagen – Details im Protokoll")

                threading.Thread(target=task, daemon=True).start()
        else:
            self._is_paused = False
            self.game_page.set_paused(False)
            if device.is_local_pc:
                self.local_player.resume()
                self.status_signal.emit("♪ Song läuft auf diesem PC...")
            else:
                def task():
                    try:
                        self.plex_provider.resume_on_client(device)
                        self.status_signal.emit("♪ Song läuft...")
                    except Exception as e:
                        self.debug_signal.emit(f"Fortsetzen-Fehler: {e}")
                        self.status_signal.emit("Fortsetzen fehlgeschlagen – Details im Protokoll")

                threading.Thread(target=task, daemon=True).start()

    @Slot(str)
    def _on_local_playback_error(self, message: str):
        self.debug_signal.emit(f"Lokaler Wiedergabefehler: {message}")
        self.status_signal.emit("Wiedergabefehler – Details im Protokoll")

    def reveal_song(self):
        track = self.quiz_engine.current_song
        if not track:
            return
        self.game_page.show_solution_card(track)
        self.game_page.info_label.setText("Auflösung")
        self.game_page.reveal_btn.setEnabled(False)

    def stop_game_and_return(self):
        self.local_player.stop()
        self.quiz_engine.stop_session()
        self._is_paused = False
        self._active_playback_device = None
        self.game_page.set_paused(False)
        self.game_page.pause_btn.setEnabled(False)
        self.stack.setCurrentIndex(0)
        self.debug_signal.emit("Quiz beendet.")

    def closeEvent(self, event):
        self.local_player.stop()
        self.quiz_engine.stop_session()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setApplicationName("Plexster")
    app.setStyleSheet(APP_STYLESHEET)

    window = PlexsterApp()
    window.show()
    sys.exit(app.exec())
