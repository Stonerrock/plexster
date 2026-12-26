import threading
from typing import Tuple

from PySide6.QtCore import Qt, Signal, Slot
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)
from plexapi.server import PlexServer

from ui.theme import AccentCheckBox, create_app_icon, set_widget_property


class PlexSettingsDialog(QDialog):
    """Einstellungs-Dialog zum Aktivieren/Konfigurieren von Plex Media Server."""

    test_finished = Signal(str, str)  # (state, message)

    def __init__(self, plex_enabled: bool, url: str, token: str, parent=None):
        super().__init__(parent)
        self.setObjectName("settingsDialog")
        self.setWindowTitle("Einstellungen – Plexster")
        self.setWindowIcon(create_app_icon())
        self.setModal(True)
        self.setMinimumWidth(460)

        self._init_ui(plex_enabled, url, token)
        self.test_finished.connect(self._on_test_finished)

    def _init_ui(self, plex_enabled: bool, url: str, token: str):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)

        header = QLabel("EINSTELLUNGEN")
        header.setObjectName("appTitle")
        header.setStyleSheet("font-size: 20px; letter-spacing: 2px;")
        layout.addWidget(header)

        subtitle = QLabel("Plex-Integration und Server-Zugangsdaten verwalten.")
        subtitle.setObjectName("appSubtitle")
        layout.addWidget(subtitle)

        # Plex aktivieren / deaktivieren
        self.plex_enabled_checkbox = AccentCheckBox("Plex Media Server aktivieren")
        self.plex_enabled_checkbox.setFixedHeight(28)
        self.plex_enabled_checkbox.setChecked(plex_enabled)
        self.plex_enabled_checkbox.toggled.connect(self._update_fields_enabled)
        layout.addWidget(self.plex_enabled_checkbox)

        # Karte: Plex-Zugangsdaten
        self.creds_card = QFrame()
        self.creds_card.setObjectName("card")
        creds_layout = QVBoxLayout(self.creds_card)
        creds_layout.setContentsMargins(18, 16, 18, 16)
        creds_layout.setSpacing(12)

        card_title = QLabel("PLEX-ZUGANGSDATEN")
        card_title.setObjectName("sectionTitle")
        creds_layout.addWidget(card_title)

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

        hint = QLabel("Die Zugangsdaten werden nur lokal in config.json gespeichert.")
        hint.setObjectName("hintText")
        creds_layout.addWidget(hint)

        layout.addWidget(self.creds_card)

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
        layout.addLayout(footer)

        self._update_fields_enabled(plex_enabled)

    def _update_fields_enabled(self, enabled: bool):
        self.creds_card.setEnabled(enabled)

    def _toggle_token_visibility(self):
        if self.token_input.echoMode() == QLineEdit.Password:
            self.token_input.setEchoMode(QLineEdit.Normal)
            self.toggle_token_btn.setText("Verbergen")
        else:
            self.token_input.setEchoMode(QLineEdit.Password)
            self.toggle_token_btn.setText("Anzeigen")

    def _set_test_status(self, state: str, text: str):
        self.test_status_label.setText(text)
        set_widget_property(self.test_status_label, "state", state)

    def _test_connection(self):
        url = self.url_input.text().strip()
        token = self.token_input.text().strip()
        if not url or not token:
            self._set_test_status("error", "URL und Token eingeben")
            return

        self.test_btn.setEnabled(False)
        self.test_btn.setText("Teste …")
        self._set_test_status("connecting", "Verbinde …")

        def task():
            try:
                server = PlexServer(url, token)
                self.test_finished.emit("connected", f"OK: {server.friendlyName}")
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

    def get_values(self) -> Tuple[bool, str, str]:
        return (
            self.plex_enabled_checkbox.isChecked(),
            self.url_input.text().strip(),
            self.token_input.text().strip(),
        )
