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

from core.config import DEFAULT_URL
from ui.theme import AccentCheckBox, ChevronComboBox, set_widget_property


class SettingsPage(QWidget):
    """Einstellungsseite mit Quellen-Umschalter (Plex / Lokaler Ordner) und Quiz-Optionen."""

    start_quiz = Signal()
    source_mode_changed = Signal(str)
    local_folder_changed = Signal(str)
    musicbrainz_toggled = Signal(bool)

    def __init__(self):
        super().__init__()
        self.setObjectName("root")
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        # Header
        header_layout = QHBoxLayout()
        header_layout.setSpacing(12)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title_label = QLabel("PLEXSTER")
        title_label.setObjectName("appTitle")
        subtitle_label = QLabel("Musik-Quiz für Plex & lokale Ordner")
        subtitle_label.setObjectName("appSubtitle")
        title_col.addWidget(title_label)
        title_col.addWidget(subtitle_label)

        self.status_pill = QLabel("● Nicht verbunden")
        self.status_pill.setObjectName("statusPill")
        self.status_pill.setProperty("state", "idle")
        self.status_pill.setAlignment(Qt.AlignCenter)

        header_layout.addLayout(title_col)
        header_layout.addStretch(1)
        header_layout.addWidget(self.status_pill, alignment=Qt.AlignVCenter)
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

        seg_frame = QFrame()
        seg_frame.setObjectName("segmentedContainer")
        seg_layout = QHBoxLayout(seg_frame)
        seg_layout.setContentsMargins(3, 3, 3, 3)
        seg_layout.setSpacing(3)

        self.plex_tab_btn = QPushButton("Plex-Server")
        self.plex_tab_btn.setObjectName("segmentTab")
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
        source_header.addWidget(seg_frame)
        source_layout.addLayout(source_header)

        self.source_stack = QStackedWidget()

        # Tab 0: Plex-Server
        plex_page = QWidget()
        plex_page_layout = QVBoxLayout(plex_page)
        plex_page_layout.setContentsMargins(0, 0, 0, 0)
        plex_page_layout.setSpacing(11)

        conn_form = QFormLayout()
        conn_form.setSpacing(10)
        conn_form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        url_label = QLabel("Server-URL")
        url_label.setObjectName("fieldLabel")
        url_label.setMinimumWidth(112)
        self.url_input = QLineEdit(DEFAULT_URL)
        self.url_input.setPlaceholderText("http://192.168.x.x:32400")
        self.url_input.setClearButtonEnabled(True)

        token_label = QLabel("Plex-Token")
        token_label.setObjectName("fieldLabel")
        token_label.setMinimumWidth(112)
        token_row = QHBoxLayout()
        token_row.setSpacing(8)
        self.token_input = QLineEdit()
        self.token_input.setPlaceholderText("X-Plex-Token eingeben")
        self.token_input.setEchoMode(QLineEdit.Password)

        self.toggle_token_btn = QPushButton("Anzeigen")
        self.toggle_token_btn.setObjectName("smallButton")
        self.toggle_token_btn.setFixedWidth(82)
        self.toggle_token_btn.setCursor(Qt.PointingHandCursor)
        self.toggle_token_btn.clicked.connect(self._toggle_token_visibility)

        token_row.addWidget(self.token_input, 1)
        token_row.addWidget(self.toggle_token_btn)

        conn_form.addRow(url_label, self.url_input)
        conn_form.addRow(token_label, token_row)
        plex_page_layout.addLayout(conn_form)

        self.connect_btn = QPushButton("Mit Server verbinden")
        self.connect_btn.setFixedHeight(38)
        self.connect_btn.setCursor(Qt.PointingHandCursor)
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
        local_page_layout.addStretch(1)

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

        quiz_form = QFormLayout()
        quiz_form.setSpacing(10)
        quiz_form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        self.lib_label = QLabel("Musik-Mediathek")
        self.lib_label.setObjectName("fieldLabel")
        self.lib_label.setMinimumWidth(112)
        self.library_combo = ChevronComboBox()
        self.library_combo.setPlaceholderText("Erst mit Server verbinden...")

        client_label = QLabel("Abspielgerät")
        client_label.setObjectName("fieldLabel")
        client_label.setMinimumWidth(112)
        self.client_combo = ChevronComboBox()

        quiz_form.addRow(self.lib_label, self.library_combo)
        quiz_form.addRow(client_label, self.client_combo)
        quiz_layout.addLayout(quiz_form)

        self.musicbrainz_checkbox = AccentCheckBox("Original-Jahr online prüfen (MusicBrainz)")
        self.musicbrainz_checkbox.setFixedHeight(26)
        self.musicbrainz_checkbox.setToolTip(
            "Fragt während des Pufferns asynchron das früheste Erstveröffentlichungsjahr "
            "bei MusicBrainz ab (max. 1 Anfrage/Sek., Fallback auf Metadaten-Jahr)."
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
        self.set_source_mode(mode, emit_signal=True)

    def set_source_mode(self, mode: str, emit_signal: bool = False):
        is_local = mode == "local"
        self.plex_tab_btn.setChecked(not is_local)
        self.local_tab_btn.setChecked(is_local)
        self.source_stack.setCurrentIndex(1 if is_local else 0)

        self.library_combo.setEnabled(not is_local)
        self.lib_label.setEnabled(not is_local)
        self.client_combo.setEnabled(not is_local)
        self.refresh_btn.setVisible(not is_local)

        if emit_signal:
            self.source_mode_changed.emit("local" if is_local else "plex")

    def current_source_mode(self) -> str:
        return "local" if self.local_tab_btn.isChecked() else "plex"

    def _browse_folder(self):
        start_dir = self.folder_input.text().strip()
        folder = QFileDialog.getExistingDirectory(self, "Musik-Ordner auswählen", start_dir)
        if folder:
            self.folder_input.setText(folder)
            self.local_folder_changed.emit(folder)

    def _toggle_token_visibility(self):
        if self.token_input.echoMode() == QLineEdit.Password:
            self.token_input.setEchoMode(QLineEdit.Normal)
            self.toggle_token_btn.setText("Verbergen")
        else:
            self.token_input.setEchoMode(QLineEdit.Password)
            self.toggle_token_btn.setText("Anzeigen")

    def set_connection_state(self, state: str, text: str):
        self.status_pill.setText(f"● {text}")
        set_widget_property(self.status_pill, "state", state)
        if state == "connecting":
            self.connect_btn.setEnabled(False)
            self.connect_btn.setText("Verbinde...")
        else:
            self.connect_btn.setEnabled(True)
            self.connect_btn.setText("Mit Server verbinden")
