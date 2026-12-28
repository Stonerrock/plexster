from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QCheckBox, QComboBox, QWidget

APP_STYLESHEET = """
QMainWindow, QDialog#settingsDialog, QWidget#root {
    background-color: #121417;
    color: #F3F4F6;
    font-family: "Segoe UI", "Inter", system-ui, sans-serif;
    font-size: 13px;
}

QLabel#loadingBadge {
    background-color: #2A2213;
    border: 1px solid #6B4E16;
    border-radius: 8px;
    padding: 3px 9px;
    color: #F59E0B;
    font-size: 11px;
    font-weight: 700;
}

QPushButton#pauseButton {
    background-color: #252A34;
    border: 1px solid #3B4252;
    border-radius: 10px;
    color: #F3F4F6;
    font-size: 15px;
    font-weight: 700;
}

QPushButton#pauseButton:hover:enabled {
    background-color: #2F3643;
    border-color: #E5A00D;
}

QPushButton#pauseButton:pressed:enabled {
    background-color: #20242D;
}

QPushButton#pauseButton[paused="true"]:enabled {
    background-color: #2A2213;
    border: 1px solid #E5A00D;
    color: #E5A00D;
}

QPushButton#pauseButton:disabled {
    background-color: #232730;
    border: 1px solid #252932;
    color: #565D6A;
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

QLabel#appFooterVersion {
    color: #6B7280;
    font-size: 11px;
    font-weight: 600;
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

QLabel#hintText {
    color: #6B7280;
    font-size: 11px;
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

QFrame#segmentedContainer {
    background-color: #121417;
    border: 1px solid #2A2F3A;
    border-radius: 9px;
}

QPushButton#segmentTab {
    background-color: transparent;
    border: none;
    border-radius: 7px;
    color: #9CA3AF;
    font-size: 12px;
    font-weight: 700;
    padding: 7px 14px;
}

QPushButton#segmentTab:hover:!checked {
    color: #E5E7EB;
    background-color: #1C1F26;
}

QPushButton#segmentTab:checked {
    background-color: #E5A00D;
    color: #121417;
}

QPushButton#segmentTab[plexDisabled="true"] {
    color: #565D6A;
    background-color: transparent;
    border: 1px solid transparent;
}

QPushButton#segmentTab[plexDisabled="true"]:hover {
    color: #9CA3AF;
    background-color: #1A1E25;
    border: 1px solid #343B48;
}

QPushButton#connectStatusBtn {
    border-radius: 8px;
    padding: 7px 14px;
    font-size: 12px;
    font-weight: 700;
}

QPushButton#connectStatusBtn[connState="idle"] {
    background-color: #252A34;
    border: 1px solid #343B48;
    color: #F3F4F6;
}

QPushButton#connectStatusBtn[connState="idle"]:hover:enabled {
    background-color: #2F3643;
    border-color: #E5A00D;
}

QPushButton#connectStatusBtn[connState="connecting"] {
    background-color: #2A2213;
    border: 1px solid #6B4E16;
    color: #F59E0B;
}

QPushButton#connectStatusBtn[connState="connected"] {
    background-color: #15803D;
    border: 1px solid #22C55E;
    color: #FFFFFF;
}

QPushButton#connectStatusBtn[connState="connected"]:disabled {
    background-color: #15803D;
    border: 1px solid #22C55E;
    color: #FFFFFF;
}

QPushButton#connectStatusBtn[connState="connected"]:hover:enabled {
    background-color: #16A34A;
}

QPushButton#connectStatusBtn[connState="error"] {
    background-color: #B91C1C;
    border: 1px solid #EF4444;
    color: #FFFFFF;
}

QPushButton#connectStatusBtn[connState="error"]:hover:enabled {
    background-color: #DC2626;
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

    painter.setBrush(QColor("#1C1F26"))
    painter.setPen(QColor("#2A2F3A"))
    painter.drawRoundedRect(6, 6, size - 12, size - 12, 28, 28)

    ring_color = QColor("#E5A00D")
    ring_color.setAlpha(70)
    painter.setBrush(Qt.NoBrush)
    pen = QPen(ring_color, 5)
    painter.setPen(pen)
    painter.drawEllipse(26, 26, size - 52, size - 52)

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


def set_widget_property(widget: QWidget, name: str, value: str) -> None:
    """Aktualisiert eine Qt-Dynamic-Property und erzwingt ein QSS-Repaint."""
    widget.setProperty(name, value)
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


class ChevronComboBox(QComboBox):
    """QComboBox mit sauber gezeichnetem Vektor-Chevron (HiDPI-tauglich)."""

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        color = QColor("#E5A00D") if self.hasFocus() else QColor("#9CA3AF")
        if not self.isEnabled():
            color = QColor("#565D6A")
        pen = QPen(color, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        painter.setPen(pen)
        cx = self.width() - 16
        cy = self.height() / 2.0
        painter.drawPolyline(QPolygonF([
            QPointF(cx - 4.5, cy - 2.0),
            QPointF(cx, cy + 2.5),
            QPointF(cx + 4.5, cy - 2.0),
        ]))
        painter.end()


class AccentCheckBox(QCheckBox):
    """QCheckBox mit selbst gezeichnetem Plex-Gold-Häkchen für dunkle Oberflächen."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        box_size = 18.0
        y = (self.height() - box_size) / 2.0
        box_rect = QRectF(1.0, y, box_size, box_size)

        if self.isChecked():
            painter.setBrush(QColor("#E5A00D"))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(box_rect, 5.0, 5.0)

            pen = QPen(QColor("#121417"), 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            painter.setPen(pen)
            painter.drawPolyline(QPolygonF([
                QPointF(box_rect.left() + 4.5, box_rect.top() + 9.2),
                QPointF(box_rect.left() + 8.0, box_rect.top() + 12.8),
                QPointF(box_rect.left() + 13.8, box_rect.top() + 5.8),
            ]))
        else:
            painter.setBrush(QColor("#14171D"))
            border_color = QColor("#E5A00D") if self.underMouse() else QColor("#3B4252")
            pen = QPen(border_color, 1.4, Qt.SolidLine)
            painter.setPen(pen)
            painter.drawRoundedRect(box_rect, 5.0, 5.0)

        text_color = QColor("#D1D5DB") if self.isEnabled() else QColor("#565D6A")
        painter.setPen(text_color)
        font = self.font()
        font.setPointSizeF(9.2)
        painter.setFont(font)
        text_rect = QRectF(box_size + 10.0, 0.0, self.width() - box_size - 10.0, self.height())
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, self.text())
        painter.end()
