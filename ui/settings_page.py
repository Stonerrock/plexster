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

from core.i18n import t
from core.version import APP_VERSION
from ui.theme import AccentCheckBox, ChevronComboBox, set_widget_property


class SettingsPage(QWidget):
    """Aufgeräumter Startbildschirm mit Quellen-Auswahl, Lade-Status und Live-i18n."""

    start_quiz = Signal()
    open_settings_requested = Signal()
    source_mode_changed = Signal(str)
    local_folder_changed = Signal(str)
    online_check_toggled = Signal(bool)
    clear_log_requested = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("root")
        self._plex_enabled = True
        self._libraries_loading = False
        self._clients_loading = False
        self._plex_btn_state = "idle"
        self._init_ui()
        self.retranslate_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        # Header
        header_layout = QHBoxLayout()
        header_layout.setSpacing(10)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        title_row.setSpacing(8)
        title_label = QLabel("PLEXSTER")
        title_label.setObjectName("appTitle")
        self.version_label = QLabel(f"v{APP_VERSION}")
        self.version_label.setObjectName("versionBadge")
        title_row.addWidget(title_label)
        title_row.addWidget(self.version_label, alignment=Qt.AlignVCenter)
        title_row.addStretch(1)
        self.subtitle_label = QLabel()
        self.subtitle_label.setObjectName("appSubtitle")
        title_col.addLayout(title_row)
        title_col.addWidget(self.subtitle_label)

        self.status_pill = QLabel()
        self.status_pill.setObjectName("statusPill")
        self.status_pill.setProperty("state", "idle")
        self.status_pill.setAlignment(Qt.AlignCenter)

        self.settings_dialog_btn = QPushButton()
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
        self.source_title = QLabel()
        self.source_title.setObjectName("sectionTitle")
        source_header.addWidget(self.source_title)
        source_header.addStretch(1)

        self.source_switcher_frame = QFrame()
        self.source_switcher_frame.setObjectName("segmentedContainer")
        seg_layout = QHBoxLayout(self.source_switcher_frame)
        seg_layout.setContentsMargins(3, 3, 3, 3)
        seg_layout.setSpacing(3)

        self.plex_tab_btn = QPushButton()
        self.plex_tab_btn.setObjectName("segmentTab")
        self.plex_tab_btn.setProperty("plexDisabled", "false")
        self.plex_tab_btn.setCheckable(True)
        self.plex_tab_btn.setChecked(True)
        self.plex_tab_btn.setCursor(Qt.PointingHandCursor)

        self.local_tab_btn = QPushButton()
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

        # Tab 0: Plex-Server
        plex_page = QWidget()
        plex_page_layout = QHBoxLayout(plex_page)
        plex_page_layout.setContentsMargins(0, 4, 0, 4)
        plex_page_layout.setSpacing(10)

        self.plex_summary_label = QLabel()
        self.plex_summary_label.setObjectName("metaText")
        self.plex_summary_label.setWordWrap(True)

        self.connect_btn = QPushButton()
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

        self.folder_label = QLabel()
        self.folder_label.setObjectName("fieldLabel")
        self.folder_label.setMinimumWidth(118)

        folder_row = QHBoxLayout()
        folder_row.setSpacing(8)
        self.folder_input = QLineEdit()
        self.folder_input.setReadOnly(True)

        self.browse_folder_btn = QPushButton()
        self.browse_folder_btn.setObjectName("secondaryOutline")
        self.browse_folder_btn.setCursor(Qt.PointingHandCursor)
        self.browse_folder_btn.clicked.connect(self._browse_folder)

        folder_row.addWidget(self.folder_input, 1)
        folder_row.addWidget(self.browse_folder_btn)
        folder_form.addRow(self.folder_label, folder_row)
        local_page_layout.addLayout(folder_form)

        self.local_hint = QLabel()
        self.local_hint.setObjectName("hintText")
        self.local_hint.setWordWrap(True)
        local_page_layout.addWidget(self.local_hint)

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
        self.quiz_title = QLabel()
        self.quiz_title.setObjectName("sectionTitle")
        self.refresh_btn = QPushButton()
        self.refresh_btn.setObjectName("secondaryOutline")
        self.refresh_btn.setEnabled(False)
        self.refresh_btn.setCursor(Qt.PointingHandCursor)
        quiz_header.addWidget(self.quiz_title)
        quiz_header.addStretch(1)
        quiz_header.addWidget(self.refresh_btn)
        quiz_layout.addLayout(quiz_header)

        # Mediathek-Zeile
        self.lib_row_widget = QWidget()
        lib_row_layout = QHBoxLayout(self.lib_row_widget)
        lib_row_layout.setContentsMargins(0, 0, 0, 0)
        lib_row_layout.setSpacing(10)

        self.lib_label = QLabel()
        self.lib_label.setObjectName("fieldLabel")
        self.lib_label.setMinimumWidth(118)
        self.library_combo = ChevronComboBox()

        self.library_loading_badge = QLabel()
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

        self.client_label = QLabel()
        self.client_label.setObjectName("fieldLabel")
        self.client_label.setMinimumWidth(118)
        self.client_combo = ChevronComboBox()

        self.client_loading_badge = QLabel()
        self.client_loading_badge.setObjectName("loadingBadge")
        self.client_loading_badge.setVisible(False)

        client_row_layout.addWidget(self.client_label)
        client_row_layout.addWidget(self.client_combo, 1)
        client_row_layout.addWidget(self.client_loading_badge)
        quiz_layout.addWidget(client_row_widget)

        self.online_check_checkbox = AccentCheckBox()
        self.online_check_checkbox.setFixedHeight(26)
        self.online_check_checkbox.toggled.connect(self.online_check_toggled.emit)
        quiz_layout.addWidget(self.online_check_checkbox)

        layout.addWidget(quiz_card)

        # Karte 3: Aktivitätsprotokoll
        log_card = QFrame()
        log_card.setObjectName("card")
        log_layout = QVBoxLayout(log_card)
        log_layout.setContentsMargins(18, 13, 18, 13)
        log_layout.setSpacing(8)

        log_header = QHBoxLayout()
        self.log_title = QLabel()
        self.log_title.setObjectName("sectionTitle")
        self.clear_log_btn = QPushButton()
        self.clear_log_btn.setObjectName("smallButton")
        self.clear_log_btn.setCursor(Qt.PointingHandCursor)
        log_header.addWidget(self.log_title)
        log_header.addStretch(1)
        log_header.addWidget(self.clear_log_btn)
        log_layout.addLayout(log_header)

        self.debug_output = QTextEdit()
        self.debug_output.setObjectName("logOutput")
        self.debug_output.setReadOnly(True)
        self.debug_output.setMinimumHeight(105)
        self.debug_output.setMaximumHeight(160)
        self.clear_log_btn.clicked.connect(self.clear_log_requested.emit)
        log_layout.addWidget(self.debug_output)

        layout.addWidget(log_card, 1)

        # Haupt-CTA
        self.start_btn = QPushButton()
        self.start_btn.setObjectName("primaryGold")
        self.start_btn.setEnabled(False)
        self.start_btn.setFixedHeight(52)
        self.start_btn.setCursor(Qt.PointingHandCursor)
        self.start_btn.clicked.connect(self.start_quiz.emit)
        layout.addWidget(self.start_btn)

    def retranslate_ui(self):
        """Aktualisiert alle sichtbaren Texte der Startseite sofort in der aktiven Sprache."""
        self.subtitle_label.setText(
            t("app.subtitle") if self._plex_enabled else t("app.subtitle_local")
        )
        self.settings_dialog_btn.setText(t("settings.open_btn"))
        self.source_title.setText(t("settings.section.source"))
        self.plex_tab_btn.setText(t("settings.tab.plex"))
        self.local_tab_btn.setText(t("settings.tab.local"))
        self.plex_tab_btn.setToolTip(
            "" if self._plex_enabled else t("settings.tab.plex_disabled_tip")
        )

        self.folder_label.setText(t("settings.local.folder_label"))
        self.folder_input.setPlaceholderText(t("settings.local.folder_placeholder"))
        self.browse_folder_btn.setText(t("settings.local.browse_btn"))
        self.local_hint.setText(t("settings.local.hint"))

        self.quiz_title.setText(t("settings.section.quiz"))
        self.lib_label.setText(t("settings.library_label"))
        self.client_label.setText(t("settings.client_label"))
        self.library_loading_badge.setText(t("common.loading_badge"))
        self.client_loading_badge.setText(t("common.loading_badge"))

        if self._libraries_loading:
            self.library_combo.setPlaceholderText(t("settings.library_placeholder_loading"))
        elif self.library_combo.count() == 0:
            self.library_combo.setPlaceholderText(t("settings.library_placeholder_idle"))
        else:
            self.library_combo.setPlaceholderText(t("settings.library_placeholder_empty"))

        if self._clients_loading:
            self.client_combo.setPlaceholderText(t("settings.client_placeholder_loading"))
        else:
            self.client_combo.setPlaceholderText(t("settings.client_placeholder_empty"))

        self._update_refresh_button_label()
        self.online_check_checkbox.setText(t("settings.online_check"))
        self.online_check_checkbox.setToolTip(t("settings.online_check_tip"))

        self.log_title.setText(t("settings.section.log"))
        self.clear_log_btn.setText(t("settings.clear_log"))
        self.start_btn.setText(t("settings.start_btn"))
        self.set_plex_button_state(self._plex_btn_state)

    def _on_tab_selected(self, mode: str):
        if not self._plex_enabled and mode == "plex":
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
            self.plex_tab_btn.setToolTip(t("settings.tab.plex_disabled_tip"))
            self.subtitle_label.setText(t("app.subtitle_local"))
            self.set_libraries_loading(False)
            self.set_clients_loading(False)
            self.set_source_mode("local", emit_signal=False)
        else:
            self.plex_tab_btn.setToolTip("")
            self.subtitle_label.setText(t("app.subtitle"))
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
            self.library_combo.setPlaceholderText(t("settings.library_placeholder_loading"))
        else:
            self.library_combo.setPlaceholderText(t("settings.library_placeholder_empty"))
            self._sync_mode_visibility()
        self._update_refresh_button_label()

    def set_clients_loading(self, loading: bool):
        self._clients_loading = loading
        self.client_loading_badge.setVisible(loading and self._plex_enabled)
        if loading:
            self.client_combo.setEnabled(False)
            self.client_combo.setPlaceholderText(t("settings.client_placeholder_loading"))
        else:
            self.client_combo.setPlaceholderText(t("settings.client_placeholder_empty"))
            self._sync_mode_visibility()
        self._update_refresh_button_label()

    def _update_refresh_button_label(self):
        if self._libraries_loading or self._clients_loading:
            self.refresh_btn.setText(t("settings.refresh_btn_loading"))
            self.refresh_btn.setEnabled(False)
        else:
            self.refresh_btn.setText(t("settings.refresh_btn"))

    def _browse_folder(self):
        start_dir = self.folder_input.text().strip()
        folder = QFileDialog.getExistingDirectory(self, t("settings.local.dialog_title"), start_dir)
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
            self.connect_btn.setText(t("settings.connect.connecting"))
        elif state == "connected":
            self.connect_btn.setEnabled(True)
            self.connect_btn.setText(t("settings.connect.connected"))
        elif state == "error":
            self.connect_btn.setEnabled(True)
            self.connect_btn.setText(t("settings.connect.error"))
        else:
            self.connect_btn.setEnabled(True)
            self.connect_btn.setText(t("settings.connect.idle"))

    def set_connection_state(self, state: str, text: str):
        self.status_pill.setText(f"● {text}")
        set_widget_property(self.status_pill, "state", state)
