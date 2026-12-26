import threading
from typing import List, Optional, Tuple

from PySide6.QtCore import Qt, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from core.models import PlexServerInfo
from providers.plex_provider import PlexProvider
from ui.theme import AccentCheckBox, ChevronComboBox, create_app_icon, set_widget_property


class PlexSettingsDialog(QDialog):
    """Einstellungs-Dialog für Online-Reihenfolge, Plex-PIN-Login, Server-Auswahl & Hilfe."""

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
        year_lookup_order: str = "itunes_first",
        parent=None,
    ):
        super().__init__(parent)
        self.setObjectName("settingsDialog")
        self.setWindowTitle("Einstellungen – Plexster")
        self.setWindowIcon(create_app_icon())
        self.setModal(True)
        self.resize(560, 720)
        self.setMinimumSize(500, 560)

        self._initial_server_id = server_id
        self._initial_server_name = server_name
        self._pin_login = None
        self._pin_active = False

        self._init_ui(plex_enabled, url, token, server_id, server_name, year_lookup_order)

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
        year_lookup_order: str,
    ):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(20, 18, 20, 18)
        outer_layout.setSpacing(12)

        header = QLabel("EINSTELLUNGEN")
        header.setObjectName("appTitle")
        header.setStyleSheet("font-size: 20px; letter-spacing: 2px;")
        outer_layout.addWidget(header)

        subtitle = QLabel("Online-Jahresprüfung und Plex-Verbindung (lokal, Internet & VPN).")
        subtitle.setObjectName("appSubtitle")
        outer_layout.addWidget(subtitle)

        # Scrollbarer Hauptbereich
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background-color: transparent; border: none; }")

        content = QWidget()
        content.setObjectName("root")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 6, 0)
        layout.setSpacing(14)

        # Karte 1: Online-Jahresprüfung
        lookup_card = QFrame()
        lookup_card.setObjectName("card")
        lookup_layout = QVBoxLayout(lookup_card)
        lookup_layout.setContentsMargins(16, 14, 16, 14)
        lookup_layout.setSpacing(10)

        lookup_title = QLabel("ONLINE-JAHRESPRÜFUNG")
        lookup_title.setObjectName("sectionTitle")
        lookup_layout.addWidget(lookup_title)

        lookup_form = QFormLayout()
        lookup_form.setSpacing(10)
        lookup_form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        order_label = QLabel("Reihenfolge")
        order_label.setObjectName("fieldLabel")
        order_label.setMinimumWidth(96)

        self.order_combo = ChevronComboBox()
        self.order_combo.addItem("iTunes → MusicBrainz (Empfohlen)", "itunes_first")
        self.order_combo.addItem("MusicBrainz → iTunes", "musicbrainz_first")
        self.order_combo.setCurrentIndex(1 if year_lookup_order == "musicbrainz_first" else 0)
        lookup_form.addRow(order_label, self.order_combo)
        lookup_layout.addLayout(lookup_form)

        lookup_hint = QLabel(
            "Der zweite Dienst dient automatisch als Fallback bei Fehlern, Cooldown oder fehlendem Treffer."
        )
        lookup_hint.setObjectName("hintText")
        lookup_hint.setWordWrap(True)
        lookup_layout.addWidget(lookup_hint)
        layout.addWidget(lookup_card)

        # Checkbox: Plex aktivieren / deaktivieren
        self.plex_enabled_checkbox = AccentCheckBox("Plex Media Server aktivieren")
        self.plex_enabled_checkbox.setFixedHeight(28)
        self.plex_enabled_checkbox.setChecked(plex_enabled)
        self.plex_enabled_checkbox.toggled.connect(self._update_fields_enabled)
        layout.addWidget(self.plex_enabled_checkbox)

        # Karte 2: Plex-Verbindung (PIN-Login, Server-Auswahl, Manuelle URL, Hilfe)
        self.creds_card = QFrame()
        self.creds_card.setObjectName("card")
        creds_layout = QVBoxLayout(self.creds_card)
        creds_layout.setContentsMargins(16, 15, 16, 15)
        creds_layout.setSpacing(12)

        card_title = QLabel("PLEX-VERBINDUNG")
        card_title.setObjectName("sectionTitle")
        creds_layout.addWidget(card_title)

        # PIN-Login-Zeile
        pin_row = QHBoxLayout()
        pin_row.setSpacing(8)
        self.pin_login_btn = QPushButton("Mit Plex-Account anmelden (PIN)")
        self.pin_login_btn.setObjectName("actionBlue")
        self.pin_login_btn.setFixedHeight(40)
        self.pin_login_btn.setCursor(Qt.PointingHandCursor)
        self.pin_login_btn.clicked.connect(self._start_pin_login)
        pin_row.addWidget(self.pin_login_btn, 1)

        self.pin_cancel_btn = QPushButton("Abbrechen")
        self.pin_cancel_btn.setObjectName("secondaryOutline")
        self.pin_cancel_btn.setFixedHeight(40)
        self.pin_cancel_btn.setVisible(False)
        self.pin_cancel_btn.setCursor(Qt.PointingHandCursor)
        self.pin_cancel_btn.clicked.connect(self._cancel_pin_login)
        pin_row.addWidget(self.pin_cancel_btn)
        creds_layout.addLayout(pin_row)

        # PIN-Anzeige-Box (erscheint beim PIN-Login)
        self.pin_box = QFrame()
        self.pin_box.setObjectName("pinBox")
        self.pin_box.setStyleSheet(
            "QFrame#pinBox { background-color: #14171D; border: 1px solid #E5A00D; border-radius: 10px; }"
        )
        self.pin_box.setVisible(False)
        pin_box_layout = QVBoxLayout(self.pin_box)
        pin_box_layout.setContentsMargins(14, 12, 14, 12)
        pin_box_layout.setSpacing(8)

        self.pin_status_label = QLabel("Fordere PIN bei plex.tv an …")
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
        self.open_link_btn = QPushButton("plex.tv/link öffnen")
        self.open_link_btn.setObjectName("secondaryOutline")
        self.open_link_btn.setCursor(Qt.PointingHandCursor)
        self.open_link_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("https://plex.tv/link"))
        )

        self.copy_pin_btn = QPushButton("Code kopieren")
        self.copy_pin_btn.setObjectName("smallButton")
        self.copy_pin_btn.setCursor(Qt.PointingHandCursor)
        self.copy_pin_btn.clicked.connect(self._copy_pin_code)

        pin_actions.addStretch(1)
        pin_actions.addWidget(self.open_link_btn)
        pin_actions.addWidget(self.copy_pin_btn)
        pin_actions.addStretch(1)
        pin_box_layout.addLayout(pin_actions)
        creds_layout.addWidget(self.pin_box)

        # Server-Dropdown (eigene + freigegebene Account-Server)
        server_row = QHBoxLayout()
        server_row.setSpacing(8)
        server_label = QLabel("Plex-Server")
        server_label.setObjectName("fieldLabel")
        server_label.setMinimumWidth(96)

        self.server_combo = ChevronComboBox()
        self.server_combo.addItem("Manuelle Server-URL verwenden", ("", ""))
        if server_id or server_name:
            self.server_combo.addItem(
                f"{server_name or server_id} (Gespeichert)",
                (server_id, server_name),
            )
            self.server_combo.setCurrentIndex(1)

        self.load_servers_btn = QPushButton("Server laden")
        self.load_servers_btn.setObjectName("smallButton")
        self.load_servers_btn.setFixedHeight(32)
        self.load_servers_btn.setCursor(Qt.PointingHandCursor)
        self.load_servers_btn.clicked.connect(self._load_servers_from_token)

        server_row.addWidget(server_label)
        server_row.addWidget(self.server_combo, 1)
        server_row.addWidget(self.load_servers_btn)
        creds_layout.addLayout(server_row)

        divider = QFrame()
        divider.setObjectName("divider")
        creds_layout.addWidget(divider)

        # Manuelle Alternative (URL & Token)
        manual_label = QLabel("MANUELLE EINGABE (ALTERNATIVE)")
        manual_label.setObjectName("hintText")
        manual_label.setStyleSheet("font-weight: 700; letter-spacing: 0.5px;")
        creds_layout.addWidget(manual_label)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        url_label = QLabel("Server-URL")
        url_label.setObjectName("fieldLabel")
        url_label.setMinimumWidth(96)
        self.url_input = QLineEdit(url)
        self.url_input.setPlaceholderText("http://192.168.x.x:32400")
        self.url_input.setClearButtonEnabled(True)

        token_label = QLabel("Plex-Token")
        token_label.setObjectName("fieldLabel")
        token_label.setMinimumWidth(96)
        token_row = QHBoxLayout()
        token_row.setSpacing(8)
        self.token_input = QLineEdit(token)
        self.token_input.setPlaceholderText("X-Plex-Token eingeben")
        self.token_input.setEchoMode(QLineEdit.Password)

        self.toggle_token_btn = QPushButton("Anzeigen")
        self.toggle_token_btn.setObjectName("smallButton")
        self.toggle_token_btn.setFixedWidth(84)
        self.toggle_token_btn.setCursor(Qt.PointingHandCursor)
        self.toggle_token_btn.clicked.connect(self._toggle_token_visibility)

        token_row.addWidget(self.token_input, 1)
        token_row.addWidget(self.toggle_token_btn)

        form.addRow(url_label, self.url_input)
        form.addRow(token_label, token_row)
        creds_layout.addLayout(form)

        # Verbindung testen
        test_row = QHBoxLayout()
        test_row.setSpacing(10)
        self.test_btn = QPushButton("Verbindung testen")
        self.test_btn.setObjectName("secondaryOutline")
        self.test_btn.setCursor(Qt.PointingHandCursor)
        self.test_btn.clicked.connect(self._test_connection)

        self.test_status_label = QLabel("Noch nicht getestet")
        self.test_status_label.setObjectName("statusPill")
        self.test_status_label.setProperty("state", "idle")
        self.test_status_label.setWordWrap(True)

        test_row.addWidget(self.test_btn)
        test_row.addWidget(self.test_status_label, 1)
        creds_layout.addLayout(test_row)

        # Aufklappbare Hilfe-Infobox: die 2 Verbindungsarten
        self.help_toggle_btn = QPushButton("▸ Verbindungsarten erklärt (PIN, Manuell / VPN)")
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
        help_text = QLabel(
            "<div style='color:#D1D5DB; font-size:12px; line-height:1.45;'>"
            "<b>1. Plex-Login per PIN (Empfohlen / auch für Freunde):</b><br>"
            "Einfach über <b>plex.tv/link</b> anmelden – funktioniert lokal und unterwegs "
            "über das Internet, ohne URL oder Token heraussuchen zu müssen.<br><br>"
            "<b>2. Manuelle Eingabe (Server-URL + Plex-Token):</b><br>"
            "• <b>Lokal / per VPN (am sichersten für privat):</b> Im Heimnetz oder bei aktiver "
            "VPN-Verbindung einfach die lokale IP-Adresse (z. B. <code>http://192.168.x.x:32400</code>) "
            "samt Plex-Token eintragen.<br>"
            "• <b>Extern über das Internet:</b> Wenn auf dem Server Fernzugriff aktiv ist, "
            "die externe Adresse (z. B. <code>https://&lt;deine-domain&gt;:32400</code> oder "
            "<code>*.plex.direct</code>) samt Plex-Token eintragen."
            "</div>"
        )
        help_text.setWordWrap(True)
        help_text.setTextFormat(Qt.RichText)
        help_text.setStyleSheet("border: none; background: transparent;")
        help_layout.addWidget(help_text)
        creds_layout.addWidget(self.help_box)

        hint = QLabel("Zugangsdaten und gewählter Server werden nur lokal in config.json gespeichert.")
        hint.setObjectName("hintText")
        creds_layout.addWidget(hint)

        layout.addWidget(self.creds_card)
        layout.addStretch(1)

        scroll.setWidget(content)
        outer_layout.addWidget(scroll, 1)

        # Footer-Buttons
        footer = QHBoxLayout()
        footer.setSpacing(10)
        footer.addStretch(1)

        self.cancel_btn = QPushButton("Abbrechen")
        self.cancel_btn.setObjectName("secondaryOutline")
        self.cancel_btn.setMinimumWidth(110)
        self.cancel_btn.setFixedHeight(40)
        self.cancel_btn.setCursor(Qt.PointingHandCursor)
        self.cancel_btn.clicked.connect(self.reject)

        self.save_btn = QPushButton("Speichern")
        self.save_btn.setObjectName("primaryGold")
        self.save_btn.setMinimumWidth(120)
        self.save_btn.setFixedHeight(40)
        self.save_btn.setCursor(Qt.PointingHandCursor)
        self.save_btn.clicked.connect(self.accept)

        footer.addWidget(self.cancel_btn)
        footer.addWidget(self.save_btn)
        outer_layout.addLayout(footer)

        self._update_fields_enabled(plex_enabled)

    def _toggle_help_box(self, checked: bool):
        self.help_box.setVisible(checked)
        prefix = "▾" if checked else "▸"
        self.help_toggle_btn.setText(f"{prefix} Verbindungsarten erklärt (PIN, Manuell / VPN)")

    def _update_fields_enabled(self, enabled: bool):
        self.creds_card.setEnabled(enabled)

    def _toggle_token_visibility(self):
        if self.token_input.echoMode() == QLineEdit.Password:
            self.token_input.setEchoMode(QLineEdit.Normal)
            self.toggle_token_btn.setText("Verbergen")
        else:
            self.token_input.setEchoMode(QLineEdit.Password)
            self.toggle_token_btn.setText("Anzeigen")

    def _copy_pin_code(self):
        code = self.pin_code_label.text().strip()
        if code and code != "----":
            clipboard = QApplication.clipboard()
            if clipboard is not None:
                clipboard.setText(code)
            self.pin_status_label.setText(f"Code '{code}' kopiert – jetzt auf plex.tv/link bestätigen.")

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
        self.pin_status_label.setText("Fordere 4-stelligen PIN bei plex.tv an …")

        def task():
            try:
                pinlogin = PlexProvider.create_pin_login()
                self._pin_login = pinlogin
                pinlogin.run(timeout=180)
                code = pinlogin.pin
                if not code:
                    self.pin_login_failed.emit("Konnte keinen PIN von plex.tv abrufen.")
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
                    self.pin_login_failed.emit("PIN abgelaufen. Bitte erneut versuchen.")
                else:
                    self.pin_login_failed.emit("Anmeldung nicht abgeschlossen.")
            except Exception as e:
                if self._pin_active:
                    self.pin_login_failed.emit(f"PIN-Login fehlgeschlagen: {e}")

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
        self.pin_status_label.setText("Öffne https://plex.tv/link und gib diesen Code ein:")

    @Slot(str)
    def _on_pin_login_succeeded(self, token: str):
        self._pin_active = False
        self._pin_login = None
        self.pin_cancel_btn.setVisible(False)
        self.pin_login_btn.setEnabled(True)
        self.pin_status_label.setText("Anmeldung erfolgreich! Lade verfügbare Server …")
        self.token_input.setText(token)
        self._set_test_status("connecting", "Lade Account-Server …")
        self._load_servers_from_token(auto_select_first=True)

    @Slot(str)
    def _on_pin_login_failed(self, message: str):
        self._pin_active = False
        self._pin_login = None
        self.pin_cancel_btn.setVisible(False)
        self.pin_login_btn.setEnabled(True)
        self.pin_status_label.setText(message)
        self._set_test_status("error", "PIN-Login fehlgeschlagen")

    def _load_servers_from_token(self, auto_select_first: bool = False):
        token = self.token_input.text().strip()
        if not token:
            self._set_test_status("error", "Token fehlt oder PIN nutzen")
            return
        self.load_servers_btn.setEnabled(False)
        self.load_servers_btn.setText("Lädt …")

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
        self.load_servers_btn.setEnabled(True)
        self.load_servers_btn.setText("Server laden")

        if error_msg:
            self._set_test_status("error", "Server-Abruf fehlgeschlagen")
            self.pin_status_label.setText(f"Server konnten nicht geladen werden: {error_msg}")
            return

        prev_data = self.server_combo.currentData()
        prev_id = prev_data[0] if isinstance(prev_data, (tuple, list)) and len(prev_data) == 2 else self._initial_server_id

        self.server_combo.clear()
        self.server_combo.addItem("Manuelle Server-URL verwenden", ("", ""))
        selected_idx = 0
        for idx, srv in enumerate(servers, start=1):
            self.server_combo.addItem(srv.label, (srv.id, srv.name))
            if prev_id and srv.id == prev_id:
                selected_idx = idx

        if selected_idx == 0 and servers and getattr(self, "_auto_select_first_server", False):
            selected_idx = 1

        self.server_combo.setCurrentIndex(selected_idx)
        self._auto_select_first_server = False

        if servers:
            self.pin_box.setVisible(False)
            self._set_test_status("connected", f"{len(servers)} Server gefunden")
        else:
            self._set_test_status("error", "Keine Server im Account")

    def _test_connection(self):
        token = self.token_input.text().strip()
        url = self.url_input.text().strip()
        server_data = self.server_combo.currentData()
        server_id, server_name = server_data if isinstance(server_data, (tuple, list)) and len(server_data) == 2 else ("", "")

        if not token:
            self._set_test_status("error", "Token fehlt oder PIN nutzen")
            return
        if not server_id and not url:
            self._set_test_status("error", "Server oder URL wählen")
            return

        self.test_btn.setEnabled(False)
        self.test_btn.setText("Teste …")
        self._set_test_status("connecting", "Verbinde …")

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
                suffix = " (Account)" if server_id else f" ({used_url})"
                self.test_finished.emit("connected", f"OK: {friendly_name}{suffix}")
            except Exception as e:
                short_err = str(e).strip()
                if len(short_err) > 60:
                    short_err = short_err[:57] + "…"
                self.test_finished.emit("error", f"Fehler: {short_err}")

        threading.Thread(target=task, daemon=True).start()

    @Slot(str, str)
    def _on_test_finished(self, state: str, message: str):
        self.test_btn.setEnabled(True)
        self.test_btn.setText("Verbindung testen")
        self._set_test_status(state, message)

    def get_values(self) -> Tuple[bool, str, str, str, str, str]:
        server_data = self.server_combo.currentData()
        server_id, server_name = server_data if isinstance(server_data, (tuple, list)) and len(server_data) == 2 else ("", "")
        order = self.order_combo.currentData() or "itunes_first"
        return (
            self.plex_enabled_checkbox.isChecked(),
            self.url_input.text().strip(),
            self.token_input.text().strip(),
            server_id,
            server_name,
            order,
        )

    def reject(self):
        self._stop_pin_login_thread()
        super().reject()

    def accept(self):
        self._stop_pin_login_thread()
        super().accept()

    def closeEvent(self, event):
        self._stop_pin_login_thread()
        super().closeEvent(event)
