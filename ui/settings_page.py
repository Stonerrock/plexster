from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ui.theme import AccentCheckBox, ChevronComboBox, set_widget_property


class SettingsPage(QWidget):
    """Aufgeräumter Startbildschirm mit Quellen-Auswahl, Lade-Status und Quiz-Optionen."""

    start_quiz = Signal()
    open_settings_requested = Signal()
    source_mode_changed = Signal(str)
    local_folder_changed = Signal(str)
    musicbrainz_toggled = Signal(bool)

    def __init__(self):
        super().__init__()
        self.setObjectName("root")
        self._plex_enabled = True
        self._libraries_loading = False
        self._clients_loading = False
        self._plex_btn_state = "idle"
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        # Header
        header_layout = QHBoxLayout()
        header_layout.setSpacing(10)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title_label = QLabel("PLEXSTER")
        title_label.setObjectName("appTitle")
        self.subtitle_label = QLabel("Musik-Quiz für Plex & lokale Ordner")
        self.subtitle_label.setObjectName("appSubtitle")
        title_col.addWidget(title_label)
        title_col.addWidget(self.subtitle_label)

        self.status_pill = QLabel("● Nicht verbunden")
        self.status_pill.setObjectName("statusPill")
        self.status_pill.setProperty("state", "idle")
        self.status_pill.setAlignment(Qt.AlignCenter)

        self.settings_dialog_btn = QPushButton("Einstellungen")
        self.settings_dialog_btn.setObjectName("secondaryOutline")
        self.settings_dialog_btn.setCursor(Qt.PointingHandCursor)
        self.settings_dialog_btn.clicked.connect(self.open_settings_requested.emit)

        header_layout.addLayout(title_col)
        header_layout.addStretch(1)
        header_layout.addWidget(self.status_pill, alignment=Qt.AlignVCenter)
        header_layout.addWidget(self.settings_dialog_btn, alignment=Qt.AlignVCenter)
        layout.addLayout(header_layout)

        # Karte 1: Quelle (Plex-Server / Lokaler Ordner)
        source_card = QFrame()
        source_card.setObjectName("card")
        source_layout = QVBoxLayout(source_card)
        source_layout.setContentsMargins(18, 15, 18, 15)
        source_layout.setSpacing(12)

        source_header = QHBoxLayout()
        source_title = QLabel("1  •  QUELLE")
        source_title.setObjectName("sectionTitle")
        source_header.addWidget(source_title)
        source_header.addStretch(1)

        self.source_switcher_frame = QFrame()
        self.source_switcher_frame.setObjectName("segmentedContainer")
        seg_layout = QHBoxLayout(self.source_switcher_frame)
        seg_layout.setContentsMargins(3, 3, 3, 3)
        seg_layout.setSpacing(3)

        self.plex_tab_btn = QPushButton("Plex-Server")
        self.plex_tab_btn.setObjectName("segmentTab")
        self.plex_tab_btn.setProperty("plexDisabled", "false")
        self.plex_tab_btn.setCheckable(True)
        self.plex_tab_btn.setChecked(True)
        self.plex_tab_btn.setCursor(Qt.PointingHandCursor)

        self.local_tab_btn = QPushButton("Lokaler Ordner")
        self.local_tab_btn.setObjectName("segmentTab")
        self.local_tab_btn.setCheckable(True)
        self.local_tab_btn.setCursor(Qt.PointingHandCursor)

        self.source_btn_group = QButtonGroup(self)
        self.source_btn_group.setExclusive(True)
        self.source_btn_group.addButton(self.plex_tab_btn, 0)
        self.source_btn_group.addButton(self.local_tab_btn, 1)

        seg_layout.addWidget(self.plex_tab_btn)
        seg_layout.addWidget(self.local_tab_btn)
        source_header.addWidget(self.source_switcher_frame)
        source_layout.addLayout(source_header)

        self.source_stack = QStackedWidget()

        # Tab 0: Plex-Server (kompakte Zusammenfassung; Zugangsdaten liegen im Einstellungs-Dialog)
        plex_page = QWidget()
        plex_page_layout = QHBoxLayout(plex_page)
        plex_page_layout.setContentsMargins(0, 4, 0, 4)
        plex_page_layout.setSpacing(10)

        self.plex_summary_label = QLabel("Plex-Zugangsdaten in den Einstellungen hinterlegen.")
        self.plex_summary_label.setObjectName("metaText")
        self.plex_summary_label.setWordWrap(True)

        self.connect_btn = QPushButton("Verbinden")
        self.connect_btn.setObjectName("connectStatusBtn")
        self.connect_btn.setProperty("connState", "idle")
        self.connect_btn.setMinimumWidth(145)
        self.connect_btn.setFixedHeight(36)
        self.connect_btn.setCursor(Qt.PointingHandCursor)

        plex_page_layout.addWidget(self.plex_summary_label, 1)
        plex_page_layout.addWidget(self.connect_btn)

        # Tab 1: Lokaler Ordner
        local_page = QWidget()
        local_page_layout = QVBoxLayout(local_page)
        local_page_layout.setContentsMargins(0, 4, 0, 4)
        local_page_layout.setSpacing(10)

        folder_form = QFormLayout()
        folder_form.setSpacing(10)
        folder_form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        folder_label = QLabel("Musik-Ordner")
        folder_label.setObjectName("fieldLabel")
        folder_label.setMinimumWidth(112)

        folder_row = QHBoxLayout()
        folder_row.setSpacing(8)
        self.folder_input = QLineEdit()
        self.folder_input.setReadOnly(True)
        self.folder_input.setPlaceholderText("Kein Ordner ausgewählt...")

        self.browse_folder_btn = QPushButton("Ordner wählen…")
        self.browse_folder_btn.setObjectName("secondaryOutline")
        self.browse_folder_btn.setCursor(Qt.PointingHandCursor)
        self.browse_folder_btn.clicked.connect(self._browse_folder)

        folder_row.addWidget(self.folder_input, 1)
        folder_row.addWidget(self.browse_folder_btn)
        folder_form.addRow(folder_label, folder_row)
        local_page_layout.addLayout(folder_form)

        local_hint = QLabel("Unterstützt MP3, FLAC, M4A, OGG und WAV inkl. aller Unterordner.")
        local_hint.setObjectName("hintText")
        local_hint.setWordWrap(True)
        local_page_layout.addWidget(local_hint)

        self.source_stack.addWidget(plex_page)
        self.source_stack.addWidget(local_page)
        source_layout.addWidget(self.source_stack)

        self.plex_tab_btn.clicked.connect(lambda: self._on_tab_selected("plex"))
        self.local_tab_btn.clicked.connect(lambda: self._on_tab_selected("local"))

        layout.addWidget(source_card)

        # Karte 2: Quiz-Konfiguration
        quiz_card = QFrame()
        quiz_card.setObjectName("card")
        quiz_layout = QVBoxLayout(quiz_card)
        quiz_layout.setContentsMargins(18, 15, 18, 15)
        quiz_layout.setSpacing(12)

        quiz_header = QHBoxLayout()
        quiz_title = QLabel("2  •  QUIZ-KONFIGURATION")
        quiz_title.setObjectName("sectionTitle")
        self.refresh_btn = QPushButton("Listen aktualisieren")
        self.refresh_btn.setObjectName("secondaryOutline")
        self.refresh_btn.setEnabled(False)
        self.refresh_btn.setCursor(Qt.PointingHandCursor)
        quiz_header.addWidget(quiz_title)
        quiz_header.addStretch(1)
        quiz_header.addWidget(self.refresh_btn)
        quiz_layout.addLayout(quiz_header)

        # Mediathek-Zeile (im lokalen Modus / bei deaktiviertem Plex komplett ausblendbar)
        self.lib_row_widget = QWidget()
        lib_row_layout = QHBoxLayout(self.lib_row_widget)
        lib_row_layout.setContentsMargins(0, 0, 0, 0)
        lib_row_layout.setSpacing(10)

        self.lib_label = QLabel("Musik-Mediathek")
        self.lib_label.setObjectName("fieldLabel")
        self.lib_label.setMinimumWidth(112)
        self.library_combo = ChevronComboBox()
        self.library_combo.setPlaceholderText("Erst mit Server verbinden...")

        self.library_loading_badge = QLabel("Lädt …")
        self.library_loading_badge.setObjectName("loadingBadge")
        self.library_loading_badge.setVisible(False)

        lib_row_layout.addWidget(self.lib_label)
        lib_row_layout.addWidget(self.library_combo, 1)
        lib_row_layout.addWidget(self.library_loading_badge)
        quiz_layout.addWidget(self.lib_row_widget)

        # Abspielgerät-Zeile
        client_row_widget = QWidget()
        client_row_layout = QHBoxLayout(client_row_widget)
        client_row_layout.setContentsMargins(0, 0, 0, 0)
        client_row_layout.setSpacing(10)

        client_label = QLabel("Abspielgerät")
        client_label.setObjectName("fieldLabel")
        client_label.setMinimumWidth(112)
        self.client_combo = ChevronComboBox()

        self.client_loading_badge = QLabel("Lädt …")
        self.client_loading_badge.setObjectName("loadingBadge")
        self.client_loading_badge.setVisible(False)

        client_row_layout.addWidget(client_label)
        client_row_layout.addWidget(self.client_combo, 1)
        client_row_layout.addWidget(self.client_loading_badge)
        quiz_layout.addWidget(client_row_widget)

        self.musicbrainz_checkbox = AccentCheckBox("Original-Jahr online prüfen (iTunes / MusicBrainz)")
        self.musicbrainz_checkbox.setFixedHeight(26)
        self.musicbrainz_checkbox.setToolTip(
            "Prüft während des Pufferns asynchron das früheste Erscheinungsjahr online "
            "(Standard: iTunes → MusicBrainz, Reihenfolge in den Einstellungen änderbar)."
        )
        self.musicbrainz_checkbox.toggled.connect(self.musicbrainz_toggled.emit)
        quiz_layout.addWidget(self.musicbrainz_checkbox)

        layout.addWidget(quiz_card)

        # Karte 3: Aktivitätsprotokoll
        log_card = QFrame()
        log_card.setObjectName("card")
        log_layout = QVBoxLayout(log_card)
        log_layout.setContentsMargins(18, 13, 18, 13)
        log_layout.setSpacing(8)

        log_header = QHBoxLayout()
        log_title = QLabel("AKTIVITÄTSPROTOKOLL")
        log_title.setObjectName("sectionTitle")
        self.clear_log_btn = QPushButton("Leeren")
        self.clear_log_btn.setObjectName("smallButton")
        self.clear_log_btn.setCursor(Qt.PointingHandCursor)
        log_header.addWidget(log_title)
        log_header.addStretch(1)
        log_header.addWidget(self.clear_log_btn)
        log_layout.addLayout(log_header)

        self.debug_output = QTextEdit()
        self.debug_output.setObjectName("logOutput")
        self.debug_output.setReadOnly(True)
        self.debug_output.setMinimumHeight(105)
        self.debug_output.setMaximumHeight(160)
        self.clear_log_btn.clicked.connect(self.debug_output.clear)
        log_layout.addWidget(self.debug_output)

        layout.addWidget(log_card, 1)

        # Haupt-CTA
        self.start_btn = QPushButton("QUIZ STARTEN")
        self.start_btn.setObjectName("primaryGold")
        self.start_btn.setEnabled(False)
        self.start_btn.setFixedHeight(52)
        self.start_btn.setCursor(Qt.PointingHandCursor)
        self.start_btn.clicked.connect(self.start_quiz.emit)
        layout.addWidget(self.start_btn)

    def _on_tab_selected(self, mode: str):
        if not self._plex_enabled and mode == "plex":
            # Ausgegrauter Klick auf 'Plex-Server' öffnet direkt die Einstellungen
            self.local_tab_btn.setChecked(True)
            self.plex_tab_btn.setChecked(False)
            self.open_settings_requested.emit()
            return
        self.set_source_mode(mode, emit_signal=True)

    def set_plex_enabled(self, enabled: bool):
        """Lässt 'Plex-Server' im Umschalter sichtbar, graut es bei Deaktivierung aber aus."""
        self._plex_enabled = enabled
        self.source_switcher_frame.setVisible(True)
        set_widget_property(self.plex_tab_btn, "plexDisabled", "false" if enabled else "true")
        if not enabled:
            self.plex_tab_btn.setToolTip("Plex ist deaktiviert – klicken, um Einstellungen zu öffnen")
            self.subtitle_label.setText("Lokales Musik-Quiz")
            self.set_libraries_loading(False)
            self.set_clients_loading(False)
            self.set_source_mode("local", emit_signal=False)
        else:
            self.plex_tab_btn.setToolTip("")
            self.subtitle_label.setText("Musik-Quiz für Plex & lokale Ordner")
            self._sync_mode_visibility()

    def _sync_mode_visibility(self):
        is_local = (not self._plex_enabled) or self.local_tab_btn.isChecked()
        show_plex_fields = self._plex_enabled and not is_local
        self.lib_row_widget.setVisible(show_plex_fields)
        self.refresh_btn.setVisible(show_plex_fields)
        self.library_combo.setEnabled(show_plex_fields and not self._libraries_loading)
        self.lib_label.setEnabled(show_plex_fields)
        self.client_combo.setEnabled(show_plex_fields and not self._clients_loading)

    def set_source_mode(self, mode: str, emit_signal: bool = False):
        if not self._plex_enabled:
            mode = "local"
        is_local = mode == "local"
        self.plex_tab_btn.setChecked(not is_local)
        self.local_tab_btn.setChecked(is_local)
        self.source_stack.setCurrentIndex(1 if is_local else 0)
        self._sync_mode_visibility()

        if emit_signal:
            self.source_mode_changed.emit("local" if is_local else "plex")

    def current_source_mode(self) -> str:
        if not self._plex_enabled:
            return "local"
        return "local" if self.local_tab_btn.isChecked() else "plex"

    def set_plex_summary(self, text: str):
        self.plex_summary_label.setText(text)

    def set_libraries_loading(self, loading: bool):
        self._libraries_loading = loading
        self.library_loading_badge.setVisible(loading and self._plex_enabled)
        if loading:
            self.library_combo.setEnabled(False)
            self.library_combo.setPlaceholderText("Lade Mediatheken …")
        else:
            self.library_combo.setPlaceholderText("Keine Mediathek geladen")
            self._sync_mode_visibility()
        self._update_refresh_button_label()

    def set_clients_loading(self, loading: bool):
        self._clients_loading = loading
        self.client_loading_badge.setVisible(loading and self._plex_enabled)
        if loading:
            self.client_combo.setEnabled(False)
            self.client_combo.setPlaceholderText("Lade Abspielgeräte …")
        else:
            self.client_combo.setPlaceholderText("Abspielgerät wählen …")
            self._sync_mode_visibility()
        self._update_refresh_button_label()

    def _update_refresh_button_label(self):
        if self._libraries_loading or self._clients_loading:
            self.refresh_btn.setText("Lädt …")
            self.refresh_btn.setEnabled(False)
        else:
            self.refresh_btn.setText("Listen aktualisieren")

    def _browse_folder(self):
        start_dir = self.folder_input.text().strip()
        folder = QFileDialog.getExistingDirectory(self, "Musik-Ordner auswählen", start_dir)
        if folder:
            self.folder_input.setText(folder)
            self.local_folder_changed.emit(folder)

    def plex_button_state(self) -> str:
        return self._plex_btn_state

    def set_plex_button_state(self, state: str):
        """Aktualisiert Farbe, Text und Klick-Verhalten des Verbindungs-Buttons."""
        if state not in ("idle", "connecting", "connected", "error"):
            state = "idle"
        self._plex_btn_state = state
        set_widget_property(self.connect_btn, "connState", state)
        if state == "connecting":
            self.connect_btn.setEnabled(False)
            self.connect_btn.setText("Verbinde …")
        elif state == "connected":
            self.connect_btn.setEnabled(True)
            self.connect_btn.setText("Verbunden")
        elif state == "error":
            self.connect_btn.setEnabled(True)
            self.connect_btn.setText("Einstellungen prüfen")
        else:
            self.connect_btn.setEnabled(True)
            self.connect_btn.setText("Verbinden")

    def set_connection_state(self, state: str, text: str):
        self.status_pill.setText(f"● {text}")
        set_widget_property(self.status_pill, "state", state)
