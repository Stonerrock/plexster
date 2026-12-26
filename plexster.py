import html
import json
import os
import queue
import random
import sys
import threading
import time
from datetime import datetime

from PySide6.QtCore import Qt, QPointF, Signal, Slot
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap, QPolygonF
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from plexapi.myplex import MyPlexAccount
from plexapi.server import PlexServer


def get_base_dir() -> str:
    """Gibt das Basisverzeichnis zurück (funktioniert auch als PyInstaller-EXE)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


CONFIG_FILE = os.path.join(get_base_dir(), "config.json")
DEFAULT_URL = "http://localhost:32400"
DEFAULT_QUEUE_SIZE = 3
MIN_QUEUE_SIZE = 1
MAX_QUEUE_SIZE = 10

APP_STYLESHEET = """
QMainWindow, QWidget#root {
    background-color: #121417;
    color: #F3F4F6;
    font-family: "Segoe UI", "Inter", system-ui, sans-serif;
    font-size: 13px;
}

QWidget {
    color: #F3F4F6;
    font-family: "Segoe UI", "Inter", system-ui, sans-serif;
}

QLabel {
    background-color: transparent;
}

QLabel#appTitle {
    color: #E5A00D;
    font-size: 26px;
    font-weight: 800;
    letter-spacing: 3px;
}

QLabel#appSubtitle {
    color: #9CA3AF;
    font-size: 12px;
    font-weight: 500;
}

QLabel#sectionTitle {
    color: #E5E7EB;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 1px;
}

QLabel#fieldLabel {
    color: #9CA3AF;
    font-size: 12px;
    font-weight: 600;
}

QLabel#statusPill {
    border-radius: 11px;
    padding: 4px 12px;
    font-size: 11px;
    font-weight: 600;
    background-color: #1C1F26;
    border: 1px solid #2A2F3A;
    color: #9CA3AF;
}

QLabel#statusPill[state="idle"] {
    color: #9CA3AF;
    background-color: #1C1F26;
    border: 1px solid #2A2F3A;
}

QLabel#statusPill[state="connecting"] {
    color: #F59E0B;
    background-color: #2A2213;
    border: 1px solid #6B4E16;
}

QLabel#statusPill[state="connected"] {
    color: #22C55E;
    background-color: #13281C;
    border: 1px solid #1E5A35;
}

QLabel#statusPill[state="error"] {
    color: #EF4444;
    background-color: #2C1517;
    border: 1px solid #6E2226;
}

QFrame#card {
    background-color: #1C1F26;
    border: 1px solid #2A2F3A;
    border-radius: 12px;
}

QFrame#resultCard {
    background-color: #1C1F26;
    border: 1px solid #2A2F3A;
    border-radius: 16px;
}

QFrame#resultCard[revealed="true"] {
    background-color: #1F2127;
    border: 2px solid #E5A00D;
}

QFrame#divider {
    background-color: #2A2F3A;
    max-height: 1px;
    min-height: 1px;
    border: none;
}

QLabel#metaText {
    color: #9CA3AF;
    font-size: 12px;
    font-weight: 500;
}

QLabel#badge {
    background-color: #1C1F26;
    border: 1px solid #2A2F3A;
    border-radius: 9px;
    padding: 3px 10px;
    color: #D1D5DB;
    font-size: 11px;
    font-weight: 600;
}

QLabel#badgeReady {
    background-color: #13281C;
    border: 1px solid #1E5A35;
    border-radius: 9px;
    padding: 3px 10px;
    color: #22C55E;
    font-size: 11px;
    font-weight: 600;
}

QLabel#gameStatus {
    color: #F3F4F6;
    font-size: 17px;
    font-weight: 700;
}

QLineEdit, QComboBox {
    background-color: #14171D;
    border: 1px solid #2E3440;
    border-radius: 8px;
    padding: 8px 12px;
    color: #F3F4F6;
    font-size: 13px;
    selection-background-color: #E5A00D;
    selection-color: #121417;
}

QLineEdit:focus, QComboBox:focus {
    border: 1px solid #E5A00D;
    background-color: #161A21;
}

QLineEdit:disabled, QComboBox:disabled {
    color: #6B7280;
    background-color: #15181E;
    border: 1px solid #232730;
}

QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 30px;
    border: none;
    border-top-right-radius: 8px;
    border-bottom-right-radius: 8px;
}

QComboBox::down-arrow {
    image: none;
    width: 0;
    height: 0;
}

QComboBox QAbstractItemView {
    background-color: #1C1F26;
    border: 1px solid #2E3440;
    border-radius: 6px;
    color: #F3F4F6;
    selection-background-color: #2A303C;
    selection-color: #E5A00D;
    outline: 0;
    padding: 4px;
}

QTextEdit#logOutput {
    background-color: #0D1014;
    border: 1px solid #232730;
    border-radius: 8px;
    padding: 8px;
    color: #93C5FD;
    font-family: "Cascadia Code", "Consolas", "Courier New", monospace;
    font-size: 11px;
}

QPushButton {
    background-color: #252A34;
    border: 1px solid #343B48;
    border-radius: 8px;
    padding: 8px 14px;
    color: #F3F4F6;
    font-size: 13px;
    font-weight: 600;
}

QPushButton:hover:enabled {
    background-color: #2F3643;
    border-color: #454E5F;
}

QPushButton:pressed:enabled {
    background-color: #20242D;
}

QPushButton:disabled {
    background-color: #1B1E24;
    border: 1px solid #252932;
    color: #565D6A;
}

QPushButton#primaryGold {
    background-color: #E5A00D;
    border: none;
    border-radius: 10px;
    color: #121417;
    font-size: 14px;
    font-weight: 800;
    letter-spacing: 0.5px;
}

QPushButton#primaryGold:hover:enabled {
    background-color: #F2B42C;
}

QPushButton#primaryGold:pressed:enabled {
    background-color: #CC8E0B;
}

QPushButton#primaryGold:disabled {
    background-color: #232730;
    color: #565D6A;
}

QPushButton#actionBlue {
    background-color: #2D8CFF;
    border: none;
    border-radius: 10px;
    color: #FFFFFF;
    font-size: 15px;
    font-weight: 700;
}

QPushButton#actionBlue:hover:enabled {
    background-color: #4A9EFF;
}

QPushButton#actionBlue:pressed:enabled {
    background-color: #1E76E0;
}

QPushButton#actionBlue:disabled {
    background-color: #232730;
    color: #565D6A;
}

QPushButton#secondaryOutline {
    background-color: transparent;
    border: 1px solid #343B48;
    border-radius: 8px;
    color: #D1D5DB;
    font-size: 12px;
    font-weight: 600;
    padding: 7px 12px;
}

QPushButton#secondaryOutline:hover:enabled {
    background-color: #252A34;
    border-color: #E5A00D;
    color: #F3F4F6;
}

QPushButton#secondaryOutline:disabled {
    color: #565D6A;
    border-color: #232730;
}

QPushButton#ghostButton {
    background-color: transparent;
    border: none;
    color: #9CA3AF;
    font-size: 12px;
    font-weight: 600;
    padding: 6px 12px;
}

QPushButton#ghostButton:hover:enabled {
    color: #E5A00D;
}

QPushButton#smallButton {
    background-color: #14171D;
    border: 1px solid #2E3440;
    border-radius: 7px;
    color: #9CA3AF;
    font-size: 11px;
    font-weight: 600;
    padding: 5px 10px;
}

QPushButton#smallButton:hover:enabled {
    color: #F3F4F6;
    border-color: #454E5F;
}

QScrollBar:vertical {
    background: #0D1014;
    width: 8px;
    border-radius: 4px;
    margin: 2px;
}

QScrollBar::handle:vertical {
    background: #2E3440;
    min-height: 24px;
    border-radius: 4px;
}

QScrollBar::handle:vertical:hover {
    background: #454E5F;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    background: #0D1014;
    height: 8px;
    border-radius: 4px;
    margin: 2px;
}

QScrollBar::handle:horizontal {
    background: #2E3440;
    min-width: 24px;
    border-radius: 4px;
}

QScrollBar::handle:horizontal:hover {
    background: #454E5F;
}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}
"""


def create_app_icon() -> QIcon:
    """Erstellt ein klares Plexster-Icon programmatisch (keine externe Bilddatei nötig)."""
    size = 128
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)

    # Dunkler Hintergrund mit abgerundeten Ecken
    painter.setBrush(QColor("#1C1F26"))
    painter.setPen(QColor("#2A2F3A"))
    painter.drawRoundedRect(6, 6, size - 12, size - 12, 28, 28)

    # Dezenter Vinyl-Ring in Plex-Gold
    ring_color = QColor("#E5A00D")
    ring_color.setAlpha(70)
    painter.setBrush(Qt.NoBrush)
    pen = painter.pen()
    pen.setColor(ring_color)
    pen.setWidth(5)
    painter.setPen(pen)
    painter.drawEllipse(26, 26, size - 52, size - 52)

    # Zentrales Play-Symbol in Plex-Gold
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#E5A00D"))
    triangle = QPolygonF([
        QPointF(50, 38),
        QPointF(90, 64),
        QPointF(50, 90),
    ])
    painter.drawPolygon(triangle)
    painter.end()

    return QIcon(pixmap)


def clamp_queue_size(value) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return DEFAULT_QUEUE_SIZE
    return max(MIN_QUEUE_SIZE, min(MAX_QUEUE_SIZE, parsed))


def set_widget_property(widget: QWidget, name: str, value: str) -> None:
    """Aktualisiert eine Qt-Dynamic-Property und erzwingt ein QSS-Repaint."""
    widget.setProperty(name, value)
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


class ChevronComboBox(QComboBox):
    """QComboBox mit sauber gezeichnetem Vektor-Chevron (HiDPI-tauglich, ohne Bilddatei)."""

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        color = QColor("#E5A00D") if self.hasFocus() else QColor("#9CA3AF")
        if not self.isEnabled():
            color = QColor("#565D6A")
        pen = painter.pen()
        pen.setColor(color)
        pen.setWidthF(1.8)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        cx = self.width() - 16
        cy = self.height() / 2.0
        painter.drawPolyline(QPolygonF([
            QPointF(cx - 4.5, cy - 2.0),
            QPointF(cx, cy + 2.5),
            QPointF(cx + 4.5, cy - 2.0),
        ]))
        painter.end()


class SettingsPage(QWidget):
    """Einstellungsseite für Serververbindung, Mediathek und Abspielgerät."""

    start_quiz = Signal()

    def __init__(self):
        super().__init__()
        self.setObjectName("root")
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(16)

        # Header
        header_layout = QHBoxLayout()
        header_layout.setSpacing(12)

        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title_label = QLabel("PLEXSTER")
        title_label.setObjectName("appTitle")
        subtitle_label = QLabel("Plex Musik-Quiz")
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

        # Karte 1: Plex-Verbindung
        conn_card = QFrame()
        conn_card.setObjectName("card")
        conn_layout = QVBoxLayout(conn_card)
        conn_layout.setContentsMargins(18, 16, 18, 16)
        conn_layout.setSpacing(12)

        conn_title = QLabel("1  •  PLEX-VERBINDUNG")
        conn_title.setObjectName("sectionTitle")
        conn_layout.addWidget(conn_title)

        conn_form = QFormLayout()
        conn_form.setSpacing(10)
        conn_form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        url_label = QLabel("Server-URL")
        url_label.setObjectName("fieldLabel")
        url_label.setMinimumWidth(108)
        self.url_input = QLineEdit(DEFAULT_URL)
        self.url_input.setPlaceholderText("http://192.168.x.x:32400")
        self.url_input.setClearButtonEnabled(True)

        token_label = QLabel("Plex-Token")
        token_label.setObjectName("fieldLabel")
        token_label.setMinimumWidth(108)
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
        conn_layout.addLayout(conn_form)

        self.connect_btn = QPushButton("Mit Server verbinden")
        self.connect_btn.setFixedHeight(38)
        self.connect_btn.setCursor(Qt.PointingHandCursor)
        conn_layout.addWidget(self.connect_btn)

        layout.addWidget(conn_card)

        # Karte 2: Quiz-Konfiguration
        quiz_card = QFrame()
        quiz_card.setObjectName("card")
        quiz_layout = QVBoxLayout(quiz_card)
        quiz_layout.setContentsMargins(18, 16, 18, 16)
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

        lib_label = QLabel("Musik-Mediathek")
        lib_label.setObjectName("fieldLabel")
        lib_label.setMinimumWidth(108)
        self.library_combo = ChevronComboBox()
        self.library_combo.setPlaceholderText("Erst mit Server verbinden...")

        client_label = QLabel("Abspielgerät")
        client_label.setObjectName("fieldLabel")
        client_label.setMinimumWidth(108)
        self.client_combo = ChevronComboBox()
        self.client_combo.setPlaceholderText("Erst mit Server verbinden...")

        quiz_form.addRow(lib_label, self.library_combo)
        quiz_form.addRow(client_label, self.client_combo)
        quiz_layout.addLayout(quiz_form)

        layout.addWidget(quiz_card)

        # Karte 3: Aktivitätsprotokoll
        log_card = QFrame()
        log_card.setObjectName("card")
        log_layout = QVBoxLayout(log_card)
        log_layout.setContentsMargins(18, 14, 18, 14)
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
        self.debug_output.setMinimumHeight(110)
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


class GamePage(QWidget):
    """Spieloberfläche mit Status-Badges, Hero-Karte und klaren Steuerungs-Buttons."""

    back_to_settings = Signal()

    def __init__(self, queue_size: int = DEFAULT_QUEUE_SIZE):
        super().__init__()
        self.setObjectName("root")
        self.queue_size = queue_size
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(18)

        # Kopfzeile mit Titel und Badges
        top_row = QHBoxLayout()
        top_row.setSpacing(10)

        brand_label = QLabel("PLEXSTER")
        brand_label.setObjectName("appTitle")
        brand_label.setStyleSheet("font-size: 20px; letter-spacing: 2px;")
        top_row.addWidget(brand_label)
        top_row.addStretch(1)

        self.round_label = QLabel("Runde 0")
        self.round_label.setObjectName("badge")
        self.queue_label = QLabel(f"Puffer: 0/{self.queue_size}")
        self.queue_label.setObjectName("badge")

        top_row.addWidget(self.round_label)
        top_row.addWidget(self.queue_label)
        layout.addLayout(top_row)

        # Aktive Ausgabe & Mediathek
        self.player_info = QLabel("Ausgabe: -  •  Mediathek: -")
        self.player_info.setObjectName("metaText")
        self.player_info.setWordWrap(True)
        layout.addWidget(self.player_info)

        divider = QFrame()
        divider.setObjectName("divider")
        layout.addWidget(divider)

        # Status-Zeile
        self.info_label = QLabel("Initialisiere Mediathek...")
        self.info_label.setObjectName("gameStatus")
        self.info_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.info_label)

        # Hero-Karte für Rätsel / Auflösung
        self.result_frame = QFrame()
        self.result_frame.setObjectName("resultCard")
        self.result_frame.setProperty("revealed", "false")
        self.result_frame.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.result_frame.setMinimumHeight(240)

        frame_layout = QVBoxLayout(self.result_frame)
        frame_layout.setContentsMargins(26, 26, 26, 26)
        frame_layout.setAlignment(Qt.AlignCenter)

        self.result_label = QLabel("")
        self.result_label.setAlignment(Qt.AlignCenter)
        self.result_label.setWordWrap(True)
        self.result_label.setTextFormat(Qt.RichText)
        frame_layout.addWidget(self.result_label)

        layout.addWidget(self.result_frame, 1)

        # Steuerungs-Buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(14)

        self.next_song_btn = QPushButton("Nächster Song")
        self.next_song_btn.setObjectName("actionBlue")
        self.next_song_btn.setFixedHeight(56)
        self.next_song_btn.setEnabled(False)
        self.next_song_btn.setCursor(Qt.PointingHandCursor)

        self.reveal_btn = QPushButton("Auflösen")
        self.reveal_btn.setObjectName("primaryGold")
        self.reveal_btn.setFixedHeight(56)
        self.reveal_btn.setEnabled(False)
        self.reveal_btn.setCursor(Qt.PointingHandCursor)

        btn_layout.addWidget(self.next_song_btn, 1)
        btn_layout.addWidget(self.reveal_btn, 1)
        layout.addLayout(btn_layout)

        # Footer
        self.settings_btn = QPushButton("← Beenden && Einstellungen")
        self.settings_btn.setObjectName("ghostButton")
        self.settings_btn.setCursor(Qt.PointingHandCursor)
        self.settings_btn.clicked.connect(self.back_to_settings.emit)
        layout.addWidget(self.settings_btn, alignment=Qt.AlignCenter)

    def set_revealed(self, revealed: bool):
        set_widget_property(self.result_frame, "revealed", "true" if revealed else "false")

    def show_idle_card(self):
        self.set_revealed(False)
        self.result_label.setText(
            "<div style='color:#9CA3AF; font-size:14px; line-height:1.5;'>"
            "<div style='font-size:44px; color:#E5A00D; font-weight:700; margin-bottom:10px;'>♪</div>"
            "Starte den ersten Song, sobald der Puffer gefüllt ist."
            "</div>"
        )

    def show_mystery_card(self):
        self.set_revealed(False)
        self.result_label.setText(
            "<div style='text-align:center;'>"
            "<div style='font-size:74px; font-weight:800; color:#E5A00D; line-height:1.0;'>?</div>"
            "<div style='margin-top:14px; font-size:15px; color:#D1D5DB; font-weight:600;'>"
            "Song läuft – wer kennt Interpret, Titel &amp; Jahr?"
            "</div>"
            "<div style='margin-top:6px; font-size:12px; color:#6B7280;'>"
            "Klicke auf „Auflösen“, um die Lösung anzuzeigen."
            "</div>"
            "</div>"
        )

    def show_solution_card(self, artist: str, title: str, year_str: str, album: str = ""):
        self.set_revealed(True)
        safe_artist = html.escape(artist or "Unbekannt")
        safe_title = html.escape(title or "Unbekannt")
        safe_year = html.escape(year_str) if year_str else "—"
        safe_album = html.escape(album) if album else ""

        album_html = ""
        if safe_album and album.strip().lower() != (title or "").strip().lower():
            album_html = (
                f"<div style='margin-top:12px; font-size:13px; color:#9CA3AF;'>"
                f"Album: {safe_album}</div>"
            )

        self.result_label.setText(
            "<div style='text-align:center;'>"
            f"<div style='font-size:38px; font-weight:800; color:#E5A00D; letter-spacing:1px;'>"
            f"{safe_year}</div>"
            f"<div style='margin-top:12px; font-size:22px; font-weight:700; color:#F3F4F6;'>"
            f"{safe_title}</div>"
            f"<div style='margin-top:8px; font-size:16px; font-weight:500; color:#D1D5DB;'>"
            f"{safe_artist}</div>"
            f"{album_html}"
            "</div>"
        )


class PlexsterApp(QMainWindow):
    """Hauptfenster und Controller für Plexster."""

    debug_signal = Signal(str)
    clients_loaded_signal = Signal(list)
    libraries_loaded_signal = Signal(list)
    song_ready_signal = Signal(object)
    status_signal = Signal(str)
    queue_update_signal = Signal(int)
    connection_state_signal = Signal(str, str)

    def __init__(self):
        super().__init__()
        self.plex = None
        self.account = None
        self.current_song = None
        self.song_queue = queue.Queue()
        self.all_track_ids = []
        self.remaining_tracks = []
        self.music_section = None
        self.queue_size = DEFAULT_QUEUE_SIZE
        self.round_count = 0
        self.song_revealed = False
        self.preloader_stop_event = threading.Event()
        self.preloader_stop_event.set()

        self.stack = QStackedWidget()
        self.settings_page = SettingsPage()
        self.game_page = GamePage(queue_size=self.queue_size)
        self.stack.addWidget(self.settings_page)
        self.stack.addWidget(self.game_page)
        self.setCentralWidget(self.stack)

        self.setWindowTitle("Plexster – Plex Musik-Quiz")
        self.setWindowIcon(create_app_icon())
        self.resize(560, 760)
        self.setMinimumSize(480, 640)

        self._setup_connections()
        self.load_config()

    def _setup_connections(self):
        self.settings_page.connect_btn.clicked.connect(self.connect_to_plex)
        self.settings_page.refresh_btn.clicked.connect(self.load_resources_parallel)
        self.settings_page.start_quiz.connect(self.start_game_logic)
        self.settings_page.token_input.returnPressed.connect(self.connect_to_plex)
        self.settings_page.url_input.returnPressed.connect(self.connect_to_plex)

        self.settings_page.client_combo.currentIndexChanged.connect(self.check_start_readiness)
        self.settings_page.library_combo.currentIndexChanged.connect(self.check_start_readiness)

        self.game_page.back_to_settings.connect(self.stop_game_and_return)
        self.game_page.next_song_btn.clicked.connect(self.play_current_and_preload_next)
        self.game_page.reveal_btn.clicked.connect(self.reveal_song)

        self.debug_signal.connect(self.log_debug)
        self.clients_loaded_signal.connect(self.update_client_list)
        self.libraries_loaded_signal.connect(self.update_library_list)
        self.song_ready_signal.connect(self.on_song_added_to_queue)
        self.status_signal.connect(self.game_page.info_label.setText)
        self.queue_update_signal.connect(self.update_queue_ui)
        self.connection_state_signal.connect(self.settings_page.set_connection_state)

    def log_debug(self, msg: str):
        ts = datetime.now().strftime("%H:%M:%S")
        self.settings_page.debug_output.append(f"[{ts}] {msg}")

    def load_config(self):
        url = ""
        token = ""
        queue_size = DEFAULT_QUEUE_SIZE

        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    config = json.load(f)
                url = str(config.get("url", "")).strip()
                token = str(config.get("token", "")).strip()
                queue_size = clamp_queue_size(config.get("queue_size", DEFAULT_QUEUE_SIZE))
            except Exception as e:
                self.log_debug(f"Konfiguration konnte nicht gelesen werden: {e}")

        # Optionaler Fallback auf Umgebungsvariablen
        if not url:
            url = os.environ.get("PLEX_URL", "").strip() or DEFAULT_URL
        if not token:
            token = os.environ.get("PLEX_TOKEN", "").strip()

        self.queue_size = queue_size
        self.game_page.queue_size = queue_size
        self.game_page.queue_label.setText(f"Puffer: 0/{self.queue_size}")

        self.settings_page.url_input.setText(url)
        self.settings_page.token_input.setText(token)

    def save_config(self):
        config = {
            "url": self.settings_page.url_input.text().strip(),
            "token": self.settings_page.token_input.text().strip(),
            "queue_size": self.queue_size,
        }
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(config, f, indent=2)
        except Exception as e:
            self.debug_signal.emit(f"Konfiguration konnte nicht gespeichert werden: {e}")

    def connect_to_plex(self):
        url = self.settings_page.url_input.text().strip()
        token = self.settings_page.token_input.text().strip()

        if not url or not token:
            self.connection_state_signal.emit("error", "Daten unvollständig")
            self.debug_signal.emit("Bitte Server-URL und Plex-Token eingeben.")
            return

        self.save_config()
        self.account = None
        self.plex = None
        self.settings_page.refresh_btn.setEnabled(False)
        self.check_start_readiness()
        self.connection_state_signal.emit("connecting", "Verbinde...")

        def task():
            try:
                self.debug_signal.emit("Verbinde mit Plex-Server...")
                plex = PlexServer(url, token)
                self.plex = plex
                server_name = plex.friendlyName
                self.connection_state_signal.emit("connected", f"Verbunden: {server_name}")
                self.debug_signal.emit(f"Verbunden mit '{server_name}'.")
                self.load_resources_parallel()
            except Exception as e:
                self.plex = None
                self.connection_state_signal.emit("error", "Verbindung fehlgeschlagen")
                self.debug_signal.emit(f"Verbindungsfehler: {e}")

        threading.Thread(target=task, daemon=True).start()

    def load_resources_parallel(self):
        if not self.plex:
            return
        self.settings_page.refresh_btn.setEnabled(False)
        threading.Thread(target=self.load_libraries, daemon=True).start()
        threading.Thread(target=self.load_clients, daemon=True).start()

    def load_libraries(self):
        try:
            self.debug_signal.emit("Suche Musik-Mediatheken...")
            music_sections = [s for s in self.plex.library.sections() if s.type == "artist"]
            self.libraries_loaded_signal.emit(music_sections)
        except Exception as e:
            self.debug_signal.emit(f"Fehler beim Laden der Mediatheken: {e}")

    @Slot(list)
    def update_library_list(self, sections):
        self.settings_page.library_combo.clear()
        for s in sections:
            self.settings_page.library_combo.addItem(s.title, s)
        if sections:
            self.settings_page.library_combo.setCurrentIndex(0)
        self.debug_signal.emit(f"{len(sections)} Musik-Mediathek(en) gefunden.")
        self.check_start_readiness()

    def load_clients(self):
        clients = []
        ids = set()
        token = self.settings_page.token_input.text().strip()

        try:
            self.debug_signal.emit("Suche Abspielgeräte...")
            if not self.account and token:
                try:
                    self.account = MyPlexAccount(None, None, token)
                except Exception as e:
                    self.debug_signal.emit(f"Hinweis (MyPlex-Konto): {e}")

            if self.account:
                try:
                    for speaker in self.account.sonos_speakers():
                        clients.append({"name": speaker.title, "obj": speaker, "type": "Sonos"})
                except Exception as e:
                    self.debug_signal.emit(f"Hinweis (Sonos-Suche): {e}")

                try:
                    for res in self.account.resources():
                        if "player" in res.provides:
                            try:
                                conn = res.connect()
                                clients.append({"name": res.name, "obj": conn, "type": "Remote"})
                                ids.add(res.clientIdentifier)
                            except Exception:
                                pass
                except Exception as e:
                    self.debug_signal.emit(f"Hinweis (Remote-Player): {e}")

            if self.plex:
                for client in self.plex.clients():
                    if client.machineIdentifier not in ids:
                        clients.append({"name": client.title, "obj": client, "type": "Lokal"})

            self.debug_signal.emit(f"{len(clients)} Abspielgerät(e) gefunden.")
            self.clients_loaded_signal.emit(clients)
        except Exception as e:
            self.debug_signal.emit(f"Player-Fehler: {e}")
            self.clients_loaded_signal.emit(clients)

    @Slot(list)
    def update_client_list(self, clients):
        self.settings_page.client_combo.clear()
        for c in clients:
            self.settings_page.client_combo.addItem(f"{c['name']} ({c['type']})", c)
        if clients:
            self.settings_page.client_combo.setCurrentIndex(0)
        self.settings_page.refresh_btn.setEnabled(self.plex is not None)
        self.check_start_readiness()

    def check_start_readiness(self):
        ready = (
            self.plex is not None
            and self.settings_page.client_combo.currentIndex() >= 0
            and self.settings_page.library_combo.currentIndex() >= 0
        )
        self.settings_page.start_btn.setEnabled(ready)

    def _clear_song_queue(self):
        while not self.song_queue.empty():
            try:
                self.song_queue.get_nowait()
            except queue.Empty:
                break

    def _pick_next_track(self):
        """Zieht zufällig ohne direkte Wiederholung; mischt neu, sobald alle Tracks gespielt wurden."""
        if not self.all_track_ids:
            return None
        if not self.remaining_tracks:
            self.remaining_tracks = list(self.all_track_ids)
            random.shuffle(self.remaining_tracks)
        return self.remaining_tracks.pop()

    def start_game_logic(self):
        """Startet eine neue Quiz-Runde mit eigenem Stop-Event für den Preloader."""
        self.music_section = self.settings_page.library_combo.currentData()
        client_data = self.settings_page.client_combo.currentData()
        if not self.music_section or not client_data:
            self.debug_signal.emit("Bitte gültige Mediathek und Abspielgerät auswählen.")
            return

        # Vorherigen Preloader sauber stoppen und neues Event für diese Runde anlegen
        self.preloader_stop_event.set()
        stop_event = threading.Event()
        self.preloader_stop_event = stop_event

        self._clear_song_queue()
        self.all_track_ids = []
        self.remaining_tracks = []
        self.current_song = None
        self.round_count = 0
        self.song_revealed = False

        self.game_page.round_label.setText("Runde 0")
        self.game_page.info_label.setText("Mediathek wird gescannt...")
        self.game_page.player_info.setText(
            f"Ausgabe: {client_data['name']} ({client_data['type']})  •  Mediathek: {self.music_section.title}"
        )
        self.game_page.next_song_btn.setEnabled(False)
        self.game_page.reveal_btn.setEnabled(False)
        self.game_page.show_idle_card()
        self.update_queue_ui(0)

        self.stack.setCurrentIndex(1)

        section = self.music_section
        threading.Thread(
            target=self.init_and_start_loader,
            args=(section, stop_event),
            daemon=True,
        ).start()

    def init_and_start_loader(self, section, stop_event: threading.Event):
        """Scannt die Tracks der gewählten Mediathek und füllt den Song-Puffer."""
        try:
            self.debug_signal.emit(f"Scanne '{section.title}'...")
            tracks = section.searchTracks()
            if stop_event.is_set():
                return

            self.all_track_ids = tracks
            self.remaining_tracks = list(tracks)
            random.shuffle(self.remaining_tracks)

            if not tracks:
                self.debug_signal.emit(f"Keine Songs in '{section.title}' gefunden.")
                self.status_signal.emit("Keine Songs in dieser Mediathek!")
                return

            self.debug_signal.emit(f"{len(tracks)} Songs bereit.")
            self.status_signal.emit("Lade erste Songs in den Puffer...")

            while not stop_event.is_set():
                if self.song_queue.qsize() < self.queue_size:
                    try:
                        song = self._pick_next_track()
                        if song is None:
                            break
                        song.reload()
                        if stop_event.is_set():
                            return
                        self.song_queue.put(song)
                        self.queue_update_signal.emit(self.song_queue.qsize())
                        self.song_ready_signal.emit(song)
                    except Exception as e:
                        self.debug_signal.emit(f"Preload-Fehler: {e}")
                stop_event.wait(1.0)
        except Exception as e:
            if not stop_event.is_set():
                self.debug_signal.emit(f"Fehler beim Starten des Quiz: {e}")
                self.status_signal.emit("Fehler beim Laden – Details im Protokoll")

    @Slot(int)
    def update_queue_ui(self, count: int):
        self.game_page.queue_label.setText(f"Puffer: {count}/{self.queue_size}")
        self.game_page.queue_label.setObjectName("badgeReady" if count > 0 else "badge")
        style = self.game_page.queue_label.style()
        style.unpolish(self.game_page.queue_label)
        style.polish(self.game_page.queue_label)

        if count > 0 and self.game_page.info_label.text() == "Lade erste Songs in den Puffer...":
            self.game_page.info_label.setText("Bereit für den ersten Song!")

    @Slot(object)
    def on_song_added_to_queue(self, _track):
        if self.stack.currentIndex() == 1:
            self.game_page.next_song_btn.setEnabled(not self.song_queue.empty())

    def play_current_and_preload_next(self):
        if self.song_queue.empty():
            self.status_signal.emit("Warte auf Songs im Puffer...")
            return

        client_data = self.settings_page.client_combo.currentData()
        if not client_data:
            self.status_signal.emit("Kein Abspielgerät ausgewählt")
            return

        target = client_data["obj"]
        song = self.song_queue.get()
        self.current_song = song
        self.song_revealed = False
        self.round_count += 1

        self.game_page.round_label.setText(f"Runde {self.round_count}")
        self.update_queue_ui(self.song_queue.qsize())
        self.game_page.next_song_btn.setEnabled(not self.song_queue.empty())
        self.game_page.reveal_btn.setEnabled(True)
        self.game_page.info_label.setText("Starte Wiedergabe...")
        self.game_page.show_mystery_card()

        def task():
            try:
                target.playMedia(song)
                self.status_signal.emit("♪ Song läuft...")
            except Exception as e:
                self.debug_signal.emit(f"Abspielfehler: {e}")
                self.status_signal.emit("Abspielfehler – Details im Protokoll")

        threading.Thread(target=task, daemon=True).start()

    def reveal_song(self):
        if not self.current_song:
            return

        artist = getattr(self.current_song, "grandparentTitle", None) or "Unbekannt"
        title = getattr(self.current_song, "title", None) or "Unbekannt"
        album = getattr(self.current_song, "parentTitle", None) or ""
        year = getattr(self.current_song, "year", None)
        if not year:
            try:
                year = self.current_song.album().year
            except Exception:
                year = None

        year_str = str(year) if year else ""
        self.game_page.show_solution_card(artist, title, year_str, album)
        self.game_page.info_label.setText("Auflösung")
        self.song_revealed = True
        self.game_page.reveal_btn.setEnabled(False)

    def stop_game_and_return(self):
        self.preloader_stop_event.set()
        self.stack.setCurrentIndex(0)
        self.debug_signal.emit("Quiz beendet.")

    def closeEvent(self, event):
        self.preloader_stop_event.set()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setApplicationName("Plexster")
    app.setStyleSheet(APP_STYLESHEET)

    window = PlexsterApp()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
