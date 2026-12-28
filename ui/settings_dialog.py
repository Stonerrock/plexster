import threading
from typing import List, Tuple

from PySide6.QtCore import Qt, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from core.i18n import get_language, set_language, t
from core.models import PlexServerInfo
from core.version import APP_VERSION
from providers.plex_provider import PlexProvider
from ui.theme import AccentCheckBox, ChevronComboBox, create_app_icon, set_widget_property


class PlexSettingsDialog(QDialog):
    """Einstellungs-Dialog für Sprache, Online-Reihenfolge, Plex-PIN-Login & Hilfe."""

    test_finished = Signal(str, str)  # (state, message)
    pin_code_ready = Signal(str)
    pin_login_succeeded = Signal(str)
    pin_login_failed = Signal(str)
    servers_loaded = Signal(list, str)  # (servers, error_msg)

    def __init__(
        self,
        plex_enabled: bool,
        url: str,
        token: str,
        server_id: str = "",
        server_name: str = "",
        language: str = "",
        is_connected: bool = False,
        connected_server_name: str = "",
        parent=None,
    ):
        super().__init__(parent)
        self.setObjectName("settingsDialog")
        self.setWindowIcon(create_app_icon())
        self.setModal(True)
        self.resize(560, 740)
        self.setMinimumSize(500, 560)

        self._initial_language = language or get_language()
        set_language(self._initial_language)
        self._initial_server_id = server_id
        self._initial_server_name = server_name
        self._initial_is_connected = bool(is_connected)
        self._initial_connected_server_name = connected_server_name or server_name
        self._pin_login = None
        self._pin_active = False
        self._testing_connection = False
        self._loading_servers = False
        self._has_saved_server = bool(server_id or server_name)
        self._saved_server_label_name = server_name or server_id
        self._test_state = "idle"
        self._verified_sig = None
        self._verified_message = ""
        self._initializing_ui = True

        self._init_ui(plex_enabled, url, token, server_id, server_name)
        self._initializing_ui = False
        if self._initial_is_connected and (token or server_id or url):
            self._verified_sig = self._current_test_signature()
            self._verified_message = t(
                "dialog.test_already_connected",
                name=self._initial_connected_server_name or server_name or t("common.unknown"),
            )
            self._test_state = "connected"
            self._set_test_status("connected", self._verified_message)
        self.retranslate_ui()
        self._apply_test_button_state()

        self.test_finished.connect(self._on_test_finished)
        self.pin_code_ready.connect(self._on_pin_code_ready)
        self.pin_login_succeeded.connect(self._on_pin_login_succeeded)
        self.pin_login_failed.connect(self._on_pin_login_failed)
        self.servers_loaded.connect(self._on_servers_loaded)

    def _init_ui(
        self,
        plex_enabled: bool,
        url: str,
        token: str,
        server_id: str,
        server_name: str,
    ):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(20, 18, 20, 18)
        outer_layout.setSpacing(12)

        self.header_label = QLabel()
        self.header_label.setObjectName("appTitle")
        self.header_label.setStyleSheet("font-size: 20px; letter-spacing: 2px;")
        outer_layout.addWidget(self.header_label)

        self.subtitle_label = QLabel()
        self.subtitle_label.setObjectName("appSubtitle")
        outer_layout.addWidget(self.subtitle_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background-color: transparent; border: none; }")

        content = QWidget()
        content.setObjectName("root")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 6, 0)
        layout.setSpacing(14)

        # Karte 0: Sprache
        lang_card = QFrame()
        lang_card.setObjectName("card")
        lang_layout = QVBoxLayout(lang_card)
        lang_layout.setContentsMargins(16, 13, 16, 13)
        lang_layout.setSpacing(10)

        self.lang_title = QLabel()
        self.lang_title.setObjectName("sectionTitle")
        lang_layout.addWidget(self.lang_title)

        lang_form = QFormLayout()
        lang_form.setSpacing(10)
        lang_form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.lang_label = QLabel()
        self.lang_label.setObjectName("fieldLabel")
        self.lang_label.setMinimumWidth(96)

        self.lang_combo = ChevronComboBox()
        self.lang_combo.addItem("Deutsch", "de")
        self.lang_combo.addItem("English", "en")
        self.lang_combo.setCurrentIndex(0 if self._initial_language == "de" else 1)
        self.lang_combo.currentIndexChanged.connect(self._on_language_preview_changed)
        lang_form.addRow(self.lang_label, self.lang_combo)
        lang_layout.addLayout(lang_form)
        layout.addWidget(lang_card)

        # Checkbox: Plex aktivieren / deaktivieren
        self.plex_enabled_checkbox = AccentCheckBox()
        self.plex_enabled_checkbox.setFixedHeight(28)
        self.plex_enabled_checkbox.setChecked(plex_enabled)
        self.plex_enabled_checkbox.toggled.connect(self._update_fields_enabled)
        layout.addWidget(self.plex_enabled_checkbox)

        # Karte 2: Plex-Verbindung
        self.creds_card = QFrame()
        self.creds_card.setObjectName("card")
        creds_layout = QVBoxLayout(self.creds_card)
        creds_layout.setContentsMargins(16, 15, 16, 15)
        creds_layout.setSpacing(12)

        self.card_title = QLabel()
        self.card_title.setObjectName("sectionTitle")
        creds_layout.addWidget(self.card_title)

        # Umschalter: Plex-Account (PIN) vs. Manuell (URL + Token)
        self.plex_mode_switcher = QFrame()
        self.plex_mode_switcher.setObjectName("segmentedContainer")
        mode_layout = QHBoxLayout(self.plex_mode_switcher)
        mode_layout.setContentsMargins(3, 3, 3, 3)
        mode_layout.setSpacing(3)

        self.account_tab_btn = QPushButton()
        self.account_tab_btn.setObjectName("segmentTab")
        self.account_tab_btn.setCheckable(True)
        self.account_tab_btn.setCursor(Qt.PointingHandCursor)

        self.manual_tab_btn = QPushButton()
        self.manual_tab_btn.setObjectName("segmentTab")
        self.manual_tab_btn.setCheckable(True)
        self.manual_tab_btn.setCursor(Qt.PointingHandCursor)

        self.plex_mode_group = QButtonGroup(self)
        self.plex_mode_group.setExclusive(True)
        self.plex_mode_group.addButton(self.account_tab_btn, 0)
        self.plex_mode_group.addButton(self.manual_tab_btn, 1)

        mode_layout.addWidget(self.account_tab_btn)
        mode_layout.addWidget(self.manual_tab_btn)
        creds_layout.addWidget(self.plex_mode_switcher)

        self.plex_mode_stack = QStackedWidget()

        # Tab 0: Plex-Account (PIN)
        account_page = QWidget()
        account_layout = QVBoxLayout(account_page)
        account_layout.setContentsMargins(0, 6, 0, 4)
        account_layout.setSpacing(10)

        pin_row = QHBoxLayout()
        pin_row.setSpacing(8)
        self.pin_login_btn = QPushButton()
        self.pin_login_btn.setObjectName("actionBlue")
        self.pin_login_btn.setFixedHeight(40)
        self.pin_login_btn.setCursor(Qt.PointingHandCursor)
        self.pin_login_btn.clicked.connect(self._start_pin_login)
        pin_row.addWidget(self.pin_login_btn, 1)

        self.pin_cancel_btn = QPushButton()
        self.pin_cancel_btn.setObjectName("secondaryOutline")
        self.pin_cancel_btn.setFixedHeight(40)
        self.pin_cancel_btn.setVisible(False)
        self.pin_cancel_btn.setCursor(Qt.PointingHandCursor)
        self.pin_cancel_btn.clicked.connect(self._cancel_pin_login)
        pin_row.addWidget(self.pin_cancel_btn)
        account_layout.addLayout(pin_row)

        # PIN-Anzeige-Box
        self.pin_box = QFrame()
        self.pin_box.setObjectName("pinBox")
        self.pin_box.setStyleSheet(
            "QFrame#pinBox { background-color: #14171D; border: 1px solid #E5A00D; border-radius: 10px; }"
        )
        self.pin_box.setVisible(False)
        pin_box_layout = QVBoxLayout(self.pin_box)
        pin_box_layout.setContentsMargins(14, 12, 14, 12)
        pin_box_layout.setSpacing(8)

        self.pin_status_label = QLabel()
        self.pin_status_label.setObjectName("metaText")
        self.pin_status_label.setAlignment(Qt.AlignCenter)
        pin_box_layout.addWidget(self.pin_status_label)

        self.pin_code_label = QLabel("----")
        self.pin_code_label.setAlignment(Qt.AlignCenter)
        self.pin_code_label.setStyleSheet(
            "font-size: 32px; font-weight: 800; color: #E5A00D; letter-spacing: 8px; border: none;"
        )
        pin_box_layout.addWidget(self.pin_code_label)

        pin_actions = QHBoxLayout()
        pin_actions.setSpacing(8)
        self.open_link_btn = QPushButton()
        self.open_link_btn.setObjectName("secondaryOutline")
        self.open_link_btn.setCursor(Qt.PointingHandCursor)
        self.open_link_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("https://plex.tv/link"))
        )

        self.copy_pin_btn = QPushButton()
        self.copy_pin_btn.setObjectName("smallButton")
        self.copy_pin_btn.setCursor(Qt.PointingHandCursor)
        self.copy_pin_btn.clicked.connect(self._copy_pin_code)

        pin_actions.addStretch(1)
        pin_actions.addWidget(self.open_link_btn)
        pin_actions.addWidget(self.copy_pin_btn)
        pin_actions.addStretch(1)
        pin_box_layout.addLayout(pin_actions)
        account_layout.addWidget(self.pin_box)

        # Server-Dropdown
        server_row = QHBoxLayout()
        server_row.setSpacing(8)
        self.server_label = QLabel()
        self.server_label.setObjectName("fieldLabel")
        self.server_label.setMinimumWidth(96)

        self.server_combo = ChevronComboBox()
        if server_id or server_name:
            self.server_combo.addItem(
                t("server.saved", name=server_name or server_id),
                (server_id, server_name),
            )
            self.server_combo.setCurrentIndex(0)
        self.server_combo.currentIndexChanged.connect(self._on_plex_inputs_changed)

        self.load_servers_btn = QPushButton()
        self.load_servers_btn.setObjectName("smallButton")
        self.load_servers_btn.setFixedHeight(32)
        self.load_servers_btn.setCursor(Qt.PointingHandCursor)
        self.load_servers_btn.clicked.connect(self._load_servers_from_token)

        server_row.addWidget(self.server_label)
        server_row.addWidget(self.server_combo, 1)
        server_row.addWidget(self.load_servers_btn)
        account_layout.addLayout(server_row)
        account_layout.addStretch(1)

        # Tab 1: Manuelle Eingabe (URL + Token)
        manual_page = QWidget()
        manual_layout = QVBoxLayout(manual_page)
        manual_layout.setContentsMargins(0, 6, 0, 4)
        manual_layout.setSpacing(10)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        self.url_label = QLabel()
        self.url_label.setObjectName("fieldLabel")
        self.url_label.setMinimumWidth(96)
        self.url_input = QLineEdit(url)
        self.url_input.setClearButtonEnabled(True)
        self.url_input.textChanged.connect(self._on_plex_inputs_changed)

        self.token_label = QLabel()
        self.token_label.setObjectName("fieldLabel")
        self.token_label.setMinimumWidth(96)
        token_row = QHBoxLayout()
        token_row.setSpacing(8)
        self.token_input = QLineEdit(token)
        self.token_input.setEchoMode(QLineEdit.Password)
        self.token_input.textChanged.connect(self._on_plex_inputs_changed)

        self.toggle_token_btn = QPushButton()
        self.toggle_token_btn.setObjectName("smallButton")
        self.toggle_token_btn.setFixedWidth(84)
        self.toggle_token_btn.setCursor(Qt.PointingHandCursor)
        self.toggle_token_btn.clicked.connect(self._toggle_token_visibility)

        token_row.addWidget(self.token_input, 1)
        token_row.addWidget(self.toggle_token_btn)

        form.addRow(self.url_label, self.url_input)
        form.addRow(self.token_label, token_row)
        manual_layout.addLayout(form)
        manual_layout.addStretch(1)

        self.plex_mode_stack.addWidget(account_page)
        self.plex_mode_stack.addWidget(manual_page)
        creds_layout.addWidget(self.plex_mode_stack)

        default_manual = (not (server_id or server_name)) and bool(token)
        self._set_plex_mode("manual" if default_manual else "account")
        self.account_tab_btn.clicked.connect(lambda: self._set_plex_mode("account"))
        self.manual_tab_btn.clicked.connect(lambda: self._set_plex_mode("manual"))

        # Verbindung testen
        test_row = QHBoxLayout()
        test_row.setSpacing(10)
        self.test_btn = QPushButton()
        self.test_btn.setObjectName("connectStatusBtn")
        self.test_btn.setProperty("connState", "idle")
        self.test_btn.setCursor(Qt.PointingHandCursor)
        self.test_btn.clicked.connect(self._test_connection)

        self.test_status_label = QLabel()
        self.test_status_label.setObjectName("statusPill")
        self.test_status_label.setProperty("state", "idle")
        self.test_status_label.setWordWrap(True)

        test_row.addWidget(self.test_btn)
        test_row.addWidget(self.test_status_label, 1)
        creds_layout.addLayout(test_row)

        # Aufklappbare Hilfe-Infobox
        self.help_toggle_btn = QPushButton()
        self.help_toggle_btn.setObjectName("ghostButton")
        self.help_toggle_btn.setCheckable(True)
        self.help_toggle_btn.setCursor(Qt.PointingHandCursor)
        self.help_toggle_btn.setStyleSheet("text-align: left; padding: 4px 2px; color: #E5A00D;")
        self.help_toggle_btn.toggled.connect(self._toggle_help_box)
        creds_layout.addWidget(self.help_toggle_btn)

        self.help_box = QFrame()
        self.help_box.setObjectName("helpBox")
        self.help_box.setStyleSheet(
            "QFrame#helpBox { background-color: #14171D; border: 1px solid #2A2F3A; border-radius: 8px; }"
        )
        self.help_box.setVisible(False)
        help_layout = QVBoxLayout(self.help_box)
        help_layout.setContentsMargins(12, 10, 12, 10)
        self.help_text = QLabel()
        self.help_text.setWordWrap(True)
        self.help_text.setTextFormat(Qt.RichText)
        self.help_text.setStyleSheet("border: none; background: transparent;")
        help_layout.addWidget(self.help_text)
        creds_layout.addWidget(self.help_box)

        self.storage_hint = QLabel()
        self.storage_hint.setObjectName("hintText")
        creds_layout.addWidget(self.storage_hint)

        layout.addWidget(self.creds_card)
        layout.addStretch(1)

        scroll.setWidget(content)
        outer_layout.addWidget(scroll, 1)

        # Footer-Buttons
        footer = QHBoxLayout()
        footer.setSpacing(10)
        self.version_label = QLabel(f"v{APP_VERSION}")
        self.version_label.setObjectName("appFooterVersion")
        footer.addWidget(self.version_label, alignment=Qt.AlignVCenter)
        footer.addStretch(1)

        self.cancel_btn = QPushButton()
        self.cancel_btn.setObjectName("secondaryOutline")
        self.cancel_btn.setMinimumWidth(110)
        self.cancel_btn.setFixedHeight(40)
        self.cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_btn.clicked.connect(self.reject)

        self.save_btn = QPushButton()
        self.save_btn.setObjectName("primaryGold")
        self.save_btn.setMinimumWidth(120)
        self.save_btn.setFixedHeight(40)
        self.save_btn.setCursor(Qt.PointingHandCursor)
        self.save_btn.clicked.connect(self.accept)

        footer.addWidget(self.cancel_btn)
        footer.addWidget(self.save_btn)
        outer_layout.addLayout(footer)

        self._update_fields_enabled(plex_enabled)

    def _set_plex_mode(self, mode: str):
        is_manual = mode == "manual"
        self.account_tab_btn.setChecked(not is_manual)
        self.manual_tab_btn.setChecked(is_manual)
        self.plex_mode_stack.setCurrentIndex(1 if is_manual else 0)
        if not self._initializing_ui:
            self._on_plex_inputs_changed()

    def _current_test_signature(self) -> Tuple[str, str, str]:
        token = self.token_input.text().strip()
        if self.manual_tab_btn.isChecked():
            return ("manual", self.url_input.text().strip(), token)
        server_data = self.server_combo.currentData()
        server_id = (
            server_data[0]
            if isinstance(server_data, (tuple, list)) and len(server_data) == 2
            else ""
        )
        return ("account", server_id, token)

    def _apply_test_button_state(self):
        if self._testing_connection:
            self.test_btn.setEnabled(False)
            self.test_btn.setText(t("dialog.test_btn_busy"))
            set_widget_property(self.test_btn, "connState", "connecting")
        elif self._test_state == "connected":
            self.test_btn.setEnabled(False)
            self.test_btn.setText(t("dialog.test_btn_ok"))
            set_widget_property(self.test_btn, "connState", "connected")
        elif self._test_state == "error":
            self.test_btn.setEnabled(True)
            self.test_btn.setText(t("dialog.test_btn"))
            set_widget_property(self.test_btn, "connState", "error")
        else:
            self.test_btn.setEnabled(True)
            self.test_btn.setText(t("dialog.test_btn"))
            set_widget_property(self.test_btn, "connState", "idle")

    def _on_plex_inputs_changed(self):
        if self._initializing_ui or self._testing_connection:
            return
        if self._verified_sig is not None and self._current_test_signature() == self._verified_sig:
            self._test_state = "connected"
            self._set_test_status("connected", self._verified_message)
        else:
            self._test_state = "idle"
            self._set_test_status("idle", t("dialog.test_idle"))
        self._apply_test_button_state()

    def _on_language_preview_changed(self):
        lang = self.lang_combo.currentData() or "en"
        set_language(lang)
        self.retranslate_ui()

    def retranslate_ui(self):
        """Aktualisiert sämtliche Texte im Einstellungs-Dialog sofort."""
        self.setWindowTitle(t("dialog.window_title"))
        self.header_label.setText(t("dialog.header"))
        self.subtitle_label.setText(t("dialog.subtitle"))

        self.lang_title.setText(t("dialog.section.language"))
        self.lang_label.setText(t("dialog.language_label"))
        self.lang_combo.setItemText(0, t("dialog.language_de"))
        self.lang_combo.setItemText(1, t("dialog.language_en"))

        self.plex_enabled_checkbox.setText(t("dialog.plex_enabled"))
        self.card_title.setText(t("dialog.section.plex"))
        self.account_tab_btn.setText(t("dialog.plex_mode.account"))
        self.manual_tab_btn.setText(t("dialog.plex_mode.manual"))
        self.pin_login_btn.setText(t("dialog.pin_login_btn"))
        self.pin_cancel_btn.setText(t("dialog.pin_cancel_btn"))
        self.open_link_btn.setText(t("dialog.pin.open_link"))
        self.copy_pin_btn.setText(t("dialog.pin.copy_code"))

        if self._pin_active:
            if self.pin_code_label.text() == "----":
                self.pin_status_label.setText(t("dialog.pin.requesting"))
            else:
                self.pin_status_label.setText(t("dialog.pin.instructions"))

        self.server_label.setText(t("dialog.server_label"))
        self.server_combo.setPlaceholderText(t("dialog.server_placeholder"))
        if self._has_saved_server and self.server_combo.count() == 1:
            self.server_combo.setItemText(0, t("server.saved", name=self._saved_server_label_name))
        self.load_servers_btn.setText(
            t("settings.refresh_btn_loading") if self._loading_servers else t("dialog.load_servers_btn")
        )

        self.url_label.setText(t("dialog.url_label"))
        self.url_input.setPlaceholderText(t("dialog.url_placeholder"))
        self.token_label.setText(t("dialog.token_label"))
        self.token_input.setPlaceholderText(t("dialog.token_placeholder"))
        if self.token_input.echoMode() == QLineEdit.Password:
            self.toggle_token_btn.setText(t("dialog.token_show"))
        else:
            self.toggle_token_btn.setText(t("dialog.token_hide"))

        self._apply_test_button_state()
        if self.test_status_label.property("state") == "idle":
            self.test_status_label.setText(t("dialog.test_idle"))

        prefix = "▾" if self.help_toggle_btn.isChecked() else "▸"
        self.help_toggle_btn.setText(t("dialog.help_toggle", prefix=prefix))
        self.help_text.setText(t("dialog.help_html"))

        self.storage_hint.setText(t("dialog.storage_hint"))
        self.cancel_btn.setText(t("dialog.cancel_btn"))
        self.save_btn.setText(t("dialog.save_btn"))

    def _toggle_help_box(self, checked: bool):
        self.help_box.setVisible(checked)
        prefix = "▾" if checked else "▸"
        self.help_toggle_btn.setText(t("dialog.help_toggle", prefix=prefix))

    def _update_fields_enabled(self, enabled: bool):
        self.creds_card.setEnabled(enabled)

    def _toggle_token_visibility(self):
        if self.token_input.echoMode() == QLineEdit.Password:
            self.token_input.setEchoMode(QLineEdit.Normal)
            self.toggle_token_btn.setText(t("dialog.token_hide"))
        else:
            self.token_input.setEchoMode(QLineEdit.Password)
            self.toggle_token_btn.setText(t("dialog.token_show"))

    def _copy_pin_code(self):
        code = self.pin_code_label.text().strip()
        if code and code != "----":
            clipboard = QApplication.clipboard()
            if clipboard is not None:
                clipboard.setText(code)
            self.pin_status_label.setText(t("dialog.pin.copied", code=code))

    def _set_test_status(self, state: str, text: str):
        self.test_status_label.setText(text)
        set_widget_property(self.test_status_label, "state", state)

    def _start_pin_login(self):
        self._stop_pin_login_thread()
        self._pin_active = True
        self.pin_login_btn.setEnabled(False)
        self.pin_cancel_btn.setVisible(True)
        self.pin_box.setVisible(True)
        self.pin_code_label.setText("----")
        self.pin_status_label.setText(t("dialog.pin.requesting"))

        def task():
            try:
                pinlogin = PlexProvider.create_pin_login()
                self._pin_login = pinlogin
                pinlogin.run(timeout=180)
                code = pinlogin.pin
                if not code:
                    self.pin_login_failed.emit(t("dialog.pin.error_no_code"))
                    return
                if not self._pin_active:
                    return
                self.pin_code_ready.emit(code)
                success = pinlogin.waitForLogin()
                if not self._pin_active:
                    return
                if success and pinlogin.token:
                    self.pin_login_succeeded.emit(pinlogin.token)
                elif pinlogin.expired:
                    self.pin_login_failed.emit(t("dialog.pin.error_expired"))
                else:
                    self.pin_login_failed.emit(t("dialog.pin.error_incomplete"))
            except Exception as e:
                if self._pin_active:
                    self.pin_login_failed.emit(t("dialog.pin.error_generic", error=e))

        threading.Thread(target=task, daemon=True).start()

    def _stop_pin_login_thread(self):
        self._pin_active = False
        pinlogin = self._pin_login
        self._pin_login = None
        if pinlogin is not None:
            try:
                threading.Thread(target=pinlogin.stop, daemon=True).start()
            except Exception:
                pass

    def _cancel_pin_login(self):
        self._stop_pin_login_thread()
        self.pin_box.setVisible(False)
        self.pin_cancel_btn.setVisible(False)
        self.pin_login_btn.setEnabled(True)

    @Slot(str)
    def _on_pin_code_ready(self, code: str):
        self.pin_code_label.setText(code)
        self.pin_status_label.setText(t("dialog.pin.instructions"))

    @Slot(str)
    def _on_pin_login_succeeded(self, token: str):
        self._pin_active = False
        self._pin_login = None
        self.pin_cancel_btn.setVisible(False)
        self.pin_login_btn.setEnabled(True)
        self.pin_status_label.setText(t("dialog.pin.success_loading"))
        self.token_input.setText(token)
        self._set_test_status("connecting", t("dialog.servers_loading"))
        self._load_servers_from_token(auto_select_first=True)

    @Slot(str)
    def _on_pin_login_failed(self, message: str):
        self._pin_active = False
        self._pin_login = None
        self.pin_cancel_btn.setVisible(False)
        self.pin_login_btn.setEnabled(True)
        self.pin_status_label.setText(message)
        self._set_test_status("error", t("dialog.pin.error_status"))

    def _load_servers_from_token(self, auto_select_first: bool = False):
        token = self.token_input.text().strip()
        if not token:
            self._set_test_status("error", t("dialog.test_missing_token"))
            return
        self._loading_servers = True
        self.load_servers_btn.setEnabled(False)
        self.load_servers_btn.setText(t("settings.refresh_btn_loading"))

        def task():
            try:
                servers = PlexProvider.list_account_servers(token)
                self.servers_loaded.emit(servers, "")
            except Exception as e:
                self.servers_loaded.emit([], str(e))

        self._auto_select_first_server = auto_select_first
        threading.Thread(target=task, daemon=True).start()

    @Slot(list, str)
    def _on_servers_loaded(self, servers: List[PlexServerInfo], error_msg: str):
        self._loading_servers = False
        self.load_servers_btn.setEnabled(True)
        self.load_servers_btn.setText(t("dialog.load_servers_btn"))

        if error_msg:
            self._set_test_status("error", t("dialog.servers_error_status"))
            self.pin_status_label.setText(t("dialog.servers_error_msg", error=error_msg))
            return

        prev_data = self.server_combo.currentData()
        prev_id = prev_data[0] if isinstance(prev_data, (tuple, list)) and len(prev_data) == 2 else self._initial_server_id

        self._has_saved_server = False
        self.server_combo.clear()
        selected_idx = 0
        for idx, srv in enumerate(servers):
            self.server_combo.addItem(srv.label, (srv.id, srv.name))
            if prev_id and srv.id == prev_id:
                selected_idx = idx

        if servers:
            self.server_combo.setCurrentIndex(selected_idx)
        self._auto_select_first_server = False

        if servers:
            self.pin_box.setVisible(False)
            self._on_plex_inputs_changed()
            if self._test_state != "connected":
                self._set_test_status("connected", t("dialog.servers_found", count=len(servers)))
        else:
            self._set_test_status("error", t("dialog.servers_none"))

    def _test_connection(self):
        if self._test_state == "connected" and self._verified_sig == self._current_test_signature():
            return
        token = self.token_input.text().strip()
        url = self.url_input.text().strip()
        is_manual = self.manual_tab_btn.isChecked()
        server_data = self.server_combo.currentData() if not is_manual else None
        server_id, server_name = server_data if isinstance(server_data, (tuple, list)) and len(server_data) == 2 else ("", "")

        if not token:
            self._test_state = "error"
            self._set_test_status("error", t("dialog.test_missing_token"))
            self._apply_test_button_state()
            return
        if is_manual and not url:
            self._test_state = "error"
            self._set_test_status("error", t("dialog.test_missing_target"))
            self._apply_test_button_state()
            return
        if not is_manual and not server_id:
            self._test_state = "error"
            self._set_test_status("error", t("dialog.test_missing_target"))
            self._apply_test_button_state()
            return

        self._tested_sig = self._current_test_signature()
        self._testing_connection = True
        self._test_state = "connecting"
        self._set_test_status("connecting", t("dialog.test_connecting"))
        self._apply_test_button_state()

        def task():
            try:
                temp_provider = PlexProvider()
                friendly_name, used_url = temp_provider.connect_to_server(
                    token=token,
                    server_id=server_id,
                    server_name=server_name,
                    fallback_url=url,
                    timeout=8,
                )
                suffix = t("dialog.test_ok_account") if server_id else f" ({used_url})"
                self.test_finished.emit("connected", t("dialog.test_ok", name=friendly_name, suffix=suffix))
            except Exception as e:
                short_err = str(e).strip()
                if len(short_err) > 60:
                    short_err = short_err[:57] + "…"
                self.test_finished.emit("error", t("dialog.test_error", error=short_err))

        threading.Thread(target=task, daemon=True).start()

    @Slot(str, str)
    def _on_test_finished(self, state: str, message: str):
        self._testing_connection = False
        if state == "connected":
            self._verified_sig = getattr(self, "_tested_sig", self._current_test_signature())
            self._verified_message = message
            if self._current_test_signature() == self._verified_sig:
                self._test_state = "connected"
                self._set_test_status("connected", message)
            else:
                self._on_plex_inputs_changed()
                return
        else:
            self._test_state = "error"
            self._set_test_status("error", message)
        self._apply_test_button_state()

    def get_values(self) -> Tuple[bool, str, str, str, str, str]:
        is_manual = self.manual_tab_btn.isChecked()
        server_data = self.server_combo.currentData() if not is_manual else None
        server_id, server_name = server_data if isinstance(server_data, (tuple, list)) and len(server_data) == 2 else ("", "")
        language = self.lang_combo.currentData() or self._initial_language
        return (
            self.plex_enabled_checkbox.isChecked(),
            self.url_input.text().strip(),
            self.token_input.text().strip(),
            server_id,
            server_name,
            language,
        )

    def reject(self):
        self._stop_pin_login_thread()
        set_language(self._initial_language)
        super().reject()

    def accept(self):
        self._stop_pin_login_thread()
        super().accept()

    def closeEvent(self, event):
        self._stop_pin_login_thread()
        set_language(self._initial_language)
        super().closeEvent(event)
