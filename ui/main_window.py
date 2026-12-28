import os
import sys
import threading
from datetime import datetime
from typing import List, Optional

from PySide6.QtCore import Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.config import AppConfig, load_config, save_config
from core.i18n import set_language, t
from core.models import LOCAL_PC_DEVICE, MusicLibrary, PlayerDevice
from core.quiz_engine import QuizCallbacks, QuizEngine
from core.version import APP_VERSION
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
        self._active_source_title: str = ""
        self._last_game_status_key: Optional[str] = "game.status.init"
        self._remote_devices: List[PlayerDevice] = []

        self.stack = QStackedWidget()
        self.settings_page = SettingsPage()
        self.game_page = GamePage(queue_size=self.cfg.queue_size)
        self.stack.addWidget(self.settings_page)
        self.stack.addWidget(self.game_page)

        central = QWidget()
        central.setObjectName("root")
        central_layout = QVBoxLayout(central)
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.setSpacing(0)
        central_layout.addWidget(self.stack, 1)

        footer_row = QHBoxLayout()
        footer_row.setContentsMargins(24, 0, 24, 10)
        footer_row.setSpacing(8)
        self.version_label = QLabel(f"Plexster v{APP_VERSION}")
        self.version_label.setObjectName("appFooterVersion")
        self.github_star_btn = QPushButton()
        self.github_star_btn.setObjectName("ghostButton")
        self.github_star_btn.setCursor(Qt.PointingHandCursor)
        self.github_star_btn.setStyleSheet(
            "QPushButton { color: #6B7280; font-size: 11px; font-weight: 600; padding: 2px 6px; }"
            "QPushButton:hover { color: #E5A00D; }"
        )
        self.github_star_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("https://github.com/Stonerrock/plexster"))
        )
        footer_row.addWidget(self.version_label, alignment=Qt.AlignVCenter)
        footer_row.addStretch(1)
        footer_row.addWidget(self.github_star_btn, alignment=Qt.AlignVCenter)
        central_layout.addLayout(footer_row)
        self.setCentralWidget(central)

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
        self.settings_page.online_check_toggled.connect(self._on_online_check_toggled)
        self.settings_page.clear_log_requested.connect(self._clear_logs)
        self.game_page.clear_log_requested.connect(self._clear_logs)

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
        self.status_signal.connect(self._on_status_text_updated)
        self.queue_update_signal.connect(self.update_queue_ui)
        self.connection_state_signal.connect(self._on_connection_state_changed)
        self.plex_connect_failed_signal.connect(self._on_plex_connect_failed)

    def _set_game_status(self, key: str):
        self._last_game_status_key = key
        self.game_page.info_label.setText(t(key))

    @Slot(str)
    def _on_status_text_updated(self, text: str):
        self.game_page.info_label.setText(text)
        for key in (
            "game.status.scanning",
            "game.status.no_songs",
            "game.status.buffering",
            "game.status.ready",
            "game.status.load_error",
        ):
            if text == t(key):
                self._last_game_status_key = key
                break

    def retranslate_ui(self):
        """Aktualisiert die komplette Desktop-Oberfläche live auf die aktive Sprache."""
        self.setWindowTitle(t("app.window_title"))
        self.settings_page.retranslate_ui()
        self.game_page.retranslate_ui()
        self.version_label.setText(f"Plexster v{APP_VERSION}")
        self.github_star_btn.setText(t("footer.github_star"))

        # Gerätenamen (z. B. 'Dieser PC (Lokal)' <-> 'This PC (Local)') neu rendern
        self._populate_client_list(self._remote_devices)
        if self._active_playback_device is not None and self._active_source_title:
            self.game_page.player_info.setText(
                t(
                    "game.player_info",
                    device=self._active_playback_device.label,
                    source=self._active_source_title,
                )
            )
        if self._last_game_status_key:
            self.game_page.info_label.setText(t(self._last_game_status_key))

        self._update_plex_summary()
        self._update_status_pill_for_mode()

    def _clear_logs(self):
        self.settings_page.debug_output.clear()
        self.game_page.clear_log()

    def log_debug(self, msg: str):
        ts = datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}] {msg}"
        self.settings_page.debug_output.append(line)
        self.game_page.append_log(line)

    def _apply_loaded_config(self):
        self._restoring_config = True
        cfg, err = load_config()
        set_language(cfg.language)
        if err:
            self.log_debug(err)
        self.cfg = cfg

        self.setWindowTitle(t("app.window_title"))
        self.game_page.set_queue_count(0, total=cfg.queue_size)

        self.settings_page.folder_input.setText(cfg.local_folder)
        self.settings_page.online_check_checkbox.setChecked(cfg.online_year_check)
        self.settings_page.set_plex_enabled(cfg.plex_enabled)
        if cfg.plex_enabled:
            self.settings_page.set_source_mode(cfg.source_mode, emit_signal=False)
        else:
            self.settings_page.client_combo.setCurrentIndex(0)

        self.retranslate_ui()
        self._restoring_config = False
        self.check_start_readiness()

    def _persist_config(self):
        if self._restoring_config:
            return
        self.cfg.source_mode = self.settings_page.current_source_mode()
        self.cfg.local_folder = self.settings_page.folder_input.text().strip()
        self.cfg.online_year_check = self.settings_page.online_check_checkbox.isChecked()
        err = save_config(self.cfg)
        if err:
            self.debug_signal.emit(err)

    def _update_plex_summary(self):
        if not self.cfg.plex_enabled:
            return
        if self._plex_connected and self.plex_provider.plex:
            mode_hint = (
                t("settings.plex.summary_account_mode")
                if self.cfg.plex_server_id
                else self.cfg.url
            )
            self.settings_page.set_plex_summary(
                t(
                    "settings.plex.summary_connected",
                    name=self.plex_provider.plex.friendlyName,
                    mode=mode_hint,
                )
            )
        elif self.cfg.token and self.cfg.plex_server_id:
            self.settings_page.set_plex_summary(
                t(
                    "settings.plex.summary_account",
                    name=self.cfg.plex_server_name or self.cfg.plex_server_id,
                )
            )
        elif self.cfg.url and self.cfg.token:
            self.settings_page.set_plex_summary(
                t("settings.plex.summary_url", url=self.cfg.url)
            )
        else:
            self.settings_page.set_plex_summary(t("settings.plex.summary_missing"))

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
                self.settings_page.set_connection_state(
                    "connected", t("settings.status.folder", name=folder_name)
                )
            else:
                self.settings_page.set_connection_state(
                    "idle", t("settings.status.no_folder")
                )
        else:
            if self._plex_connected and self.plex_provider.plex:
                self.settings_page.set_connection_state(
                    "connected",
                    t(
                        "settings.status.connected_server",
                        name=self.plex_provider.plex.friendlyName,
                    ),
                )
            elif self._has_valid_plex_credentials():
                self.settings_page.set_connection_state("idle", t("settings.status.idle"))
            else:
                self.settings_page.set_connection_state(
                    "error", t("settings.status.check_settings")
                )

    def open_settings_dialog(self):
        prev_lang = self.cfg.language
        dialog = PlexSettingsDialog(
            plex_enabled=self.cfg.plex_enabled,
            url=self.cfg.url,
            token=self.cfg.token,
            server_id=self.cfg.plex_server_id,
            server_name=self.cfg.plex_server_name,
            language=self.cfg.language,
            is_connected=self._plex_connected,
            connected_server_name=(
                self.plex_provider.plex.friendlyName
                if self._plex_connected and self.plex_provider.plex
                else ""
            ),
            parent=self,
        )
        if dialog.exec() != PlexSettingsDialog.Accepted:
            set_language(prev_lang)
            return

        (
            plex_enabled,
            url,
            token,
            server_id,
            server_name,
            language,
        ) = dialog.get_values()

        creds_changed = (
            (url != self.cfg.url)
            or (token != self.cfg.token)
            or (server_id != self.cfg.plex_server_id)
        )
        was_enabled = self.cfg.plex_enabled
        lang_changed = language != prev_lang

        self.cfg.plex_enabled = plex_enabled
        self.cfg.url = url
        self.cfg.token = token
        self.cfg.plex_server_id = server_id
        self.cfg.plex_server_name = server_name
        self.cfg.language = language
        set_language(language)

        if lang_changed:
            lang_label = t("dialog.language_de") if language == "de" else t("dialog.language_en")
            self.retranslate_ui()
            self.log_debug(t("log.language_changed", language=lang_label))

        if not plex_enabled:
            self._plex_connected = False
            self.plex_provider.disconnect()
            self.settings_page.library_combo.clear()
            self._populate_client_list([])
            self.settings_page.set_plex_enabled(False)
            self.settings_page.client_combo.setCurrentIndex(0)
            self.log_debug(t("log.plex_disabled"))
        else:
            self.settings_page.set_plex_enabled(True)
            if not was_enabled:
                self.log_debug(t("log.plex_enabled"))
            self._update_plex_summary()
            if (creds_changed or not self._plex_connected) and self.settings_page.current_source_mode() == "plex":
                if token and (server_id or url):
                    self.connect_to_plex()

        self._update_status_pill_for_mode()
        self.check_start_readiness()
        self._persist_config()

    def _populate_client_list(self, remote_devices: List[PlayerDevice]):
        """Befüllt das Dropdown und hält 'Dieser PC (Lokal)' immer an Index 0."""
        self._remote_devices = list(remote_devices)
        prev_device = self.settings_page.client_combo.currentData()
        prev_id = prev_device.id if isinstance(prev_device, PlayerDevice) else LOCAL_PC_DEVICE.id

        all_devices = [LOCAL_PC_DEVICE] + self._remote_devices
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
        self.log_debug(t("log.local_folder_selected", folder=folder))
        self._update_status_pill_for_mode()
        self.check_start_readiness()
        self._persist_config()

    def _on_online_check_toggled(self, checked: bool):
        state = t("log.state_enabled") if checked else t("log.state_disabled")
        self.log_debug(t("log.online_check_toggled", state=state))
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
            self.connection_state_signal.emit("error", t("settings.status.check_settings"))
            self.debug_signal.emit(t("log.plex_creds_missing"))
            return

        self._plex_connected = False
        self.settings_page.library_combo.clear()
        self._set_plex_loading(True)
        self.check_start_readiness()
        self.connection_state_signal.emit("connecting", t("settings.status.connecting"))

        def task():
            try:
                self.debug_signal.emit(t("log.plex_connecting"))
                server_name, used_url = self.plex_provider.connect_to_server(
                    token=token,
                    server_id=server_id,
                    server_name=server_name_cfg,
                    fallback_url=url,
                )
                self._plex_connected = True
                self.connection_state_signal.emit(
                    "connected", t("settings.status.connected_server", name=server_name)
                )
                hint = t("log.plex_connected_account") if server_id else used_url
                self.debug_signal.emit(t("log.plex_connected", name=server_name, hint=hint))
                self._start_resource_threads()
            except Exception as e:
                self._plex_connected = False
                self.plex_provider.disconnect()
                self.connection_state_signal.emit("error", t("settings.status.connection_failed"))
                self.debug_signal.emit(t("log.plex_connect_error", error=e))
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
            self.debug_signal.emit(t("log.searching_libraries"))
            libs = self.plex_provider.get_music_libraries()
            self.libraries_loaded_signal.emit(libs)
        except Exception as e:
            self.debug_signal.emit(t("log.libraries_error", error=e))
            self.libraries_loaded_signal.emit([])

    def _load_clients_task(self):
        token = self.cfg.token.strip()
        try:
            self.debug_signal.emit(t("log.searching_clients"))
            devices = self.plex_provider.get_clients(token, log_cb=self.debug_signal.emit)
            self.debug_signal.emit(t("log.clients_found", count=len(devices)))
            self.clients_loaded_signal.emit(devices)
        except Exception as e:
            self.debug_signal.emit(t("log.clients_error", error=e))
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
        self.debug_signal.emit(t("log.libraries_found", count=len(libraries)))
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
        online_enabled = self.settings_page.online_check_checkbox.isChecked()
        self._persist_config()

        if mode == "local":
            folder = self.settings_page.folder_input.text().strip()
            if not folder or not os.path.isdir(folder):
                self.debug_signal.emit(t("log.invalid_local_folder"))
                return
            folder_name = os.path.basename(os.path.normpath(folder)) or folder
            library = MusicLibrary(id=folder, title=folder_name)
            provider = self.local_provider
            device = LOCAL_PC_DEVICE
        else:
            library = self.settings_page.library_combo.currentData()
            device = self.settings_page.client_combo.currentData()
            if not isinstance(library, MusicLibrary) or not isinstance(device, PlayerDevice):
                self.debug_signal.emit(t("log.invalid_plex_selection"))
                return
            provider = self.plex_provider

        self.local_player.stop()
        self._is_paused = False
        self._active_playback_device = device
        self._active_source_title = library.title
        self.game_page.set_paused(False)
        self.game_page.pause_btn.setEnabled(False)
        self.game_page.set_round_count(0)
        self.game_page.player_info.setText(
            t("game.player_info", device=device.label, source=library.title)
        )
        self.game_page.next_song_btn.setEnabled(False)
        self.game_page.reveal_btn.setEnabled(False)
        self.game_page.show_idle_card()
        self.stack.setCurrentIndex(1)

        self.quiz_engine.start_session(
            provider=provider,
            library=library,
            queue_size=self.cfg.queue_size,
            online_check_enabled=online_enabled,
        )

    @Slot(int)
    def update_queue_ui(self, count: int):
        self.game_page.set_queue_count(count, total=self.cfg.queue_size)
        self.game_page.queue_label.setObjectName("badgeReady" if count > 0 else "badge")
        style = self.game_page.queue_label.style()
        style.unpolish(self.game_page.queue_label)
        style.polish(self.game_page.queue_label)

        if count > 0 and self._last_game_status_key == "game.status.buffering":
            self._set_game_status("game.status.ready")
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
            self._set_game_status("game.status.waiting")
            return

        if self.settings_page.current_source_mode() == "local":
            device = LOCAL_PC_DEVICE
        else:
            device = self.settings_page.client_combo.currentData() or LOCAL_PC_DEVICE

        self._active_playback_device = device
        self._is_paused = False
        self.game_page.set_paused(False)
        self.game_page.pause_btn.setEnabled(True)

        self.game_page.set_round_count(self.quiz_engine.round_count)
        self.game_page.next_song_btn.setEnabled(not self.quiz_engine.song_queue.empty())
        self.game_page.reveal_btn.setEnabled(True)
        self._set_game_status("game.status.starting")
        self.game_page.show_mystery_card()

        if device.is_local_pc:
            started = self.local_player.play_track(track)
            if started:
                self._set_game_status("game.status.playing_local")
        else:
            def task():
                try:
                    self.plex_provider.play_on_client(device, track)
                    self.status_signal.emit(t("game.status.playing"))
                    self._last_game_status_key = "game.status.playing"
                except Exception as e:
                    self.debug_signal.emit(t("log.play_error", error=e))
                    self.status_signal.emit(t("game.status.play_error"))
                    self._last_game_status_key = "game.status.play_error"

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
                self._set_game_status("game.status.paused")
            else:
                def task():
                    try:
                        self.plex_provider.pause_on_client(device)
                        self.status_signal.emit(t("game.status.paused"))
                        self._last_game_status_key = "game.status.paused"
                    except Exception as e:
                        self.debug_signal.emit(t("log.pause_error", error=e))
                        self.status_signal.emit(t("game.status.pause_error"))
                        self._last_game_status_key = "game.status.pause_error"

                threading.Thread(target=task, daemon=True).start()
        else:
            self._is_paused = False
            self.game_page.set_paused(False)
            if device.is_local_pc:
                self.local_player.resume()
                self._set_game_status("game.status.playing_local")
            else:
                def task():
                    try:
                        self.plex_provider.resume_on_client(device)
                        self.status_signal.emit(t("game.status.playing"))
                        self._last_game_status_key = "game.status.playing"
                    except Exception as e:
                        self.debug_signal.emit(t("log.resume_error", error=e))
                        self.status_signal.emit(t("game.status.resume_error"))
                        self._last_game_status_key = "game.status.resume_error"

                threading.Thread(target=task, daemon=True).start()

    @Slot(str)
    def _on_local_playback_error(self, message: str):
        self.debug_signal.emit(t("log.local_play_error", error=message))
        self._set_game_status("game.status.local_play_error")

    def reveal_song(self):
        track = self.quiz_engine.current_song
        if not track:
            return
        self.game_page.show_solution_card(track)
        self._set_game_status("game.status.reveal")
        self.game_page.reveal_btn.setEnabled(False)

    def stop_game_and_return(self):
        self.local_player.stop()
        self.quiz_engine.stop_session()
        self._is_paused = False
        self._active_playback_device = None
        self._active_source_title = ""
        self.game_page.set_paused(False)
        self.game_page.pause_btn.setEnabled(False)
        self.stack.setCurrentIndex(0)
        self.debug_signal.emit(t("log.quiz_stopped"))

    def closeEvent(self, event):
        self.local_player.stop()
        self.quiz_engine.stop_session()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setApplicationName("Plexster")
    app.setApplicationVersion(APP_VERSION)
    app.setStyleSheet(APP_STYLESHEET)

    window = PlexsterApp()
    window.show()
    sys.exit(app.exec())
