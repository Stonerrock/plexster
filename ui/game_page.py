import html
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.i18n import t
from core.models import TrackInfo
from ui.theme import set_widget_property


class GamePage(QWidget):
    """Spieloberfläche mit Pause/Fortsetzen, Status-Badges und Live-i18n."""

    back_to_settings = Signal()
    clear_log_requested = Signal()

    def __init__(self, queue_size: int = 3):
        super().__init__()
        self.setObjectName("root")
        self.queue_size = queue_size
        self._round_count = 0
        self._queue_count = 0
        self._is_paused = False
        self._card_mode = "idle"  # "idle" | "mystery" | "solution"
        self._last_track: Optional[TrackInfo] = None
        self._init_ui()
        self.retranslate_ui()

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

        self.round_label = QLabel()
        self.round_label.setObjectName("badge")
        self.queue_label = QLabel()
        self.queue_label.setObjectName("badge")

        top_row.addWidget(self.round_label)
        top_row.addWidget(self.queue_label)
        layout.addLayout(top_row)

        # Aktive Ausgabe & Quelle
        self.player_info = QLabel()
        self.player_info.setObjectName("metaText")
        self.player_info.setWordWrap(True)
        layout.addWidget(self.player_info)

        divider = QFrame()
        divider.setObjectName("divider")
        layout.addWidget(divider)

        # Status-Zeile
        self.info_label = QLabel()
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

        # Steuerungs-Buttons: Nächster Song | Pause/Fortsetzen | Auflösen
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)

        self.next_song_btn = QPushButton()
        self.next_song_btn.setObjectName("actionBlue")
        self.next_song_btn.setFixedHeight(56)
        self.next_song_btn.setEnabled(False)
        self.next_song_btn.setCursor(Qt.PointingHandCursor)

        self.pause_btn = QPushButton()
        self.pause_btn.setObjectName("pauseButton")
        self.pause_btn.setProperty("paused", "false")
        self.pause_btn.setFixedHeight(56)
        self.pause_btn.setEnabled(False)
        self.pause_btn.setCursor(Qt.PointingHandCursor)

        self.reveal_btn = QPushButton()
        self.reveal_btn.setObjectName("primaryGold")
        self.reveal_btn.setFixedHeight(56)
        self.reveal_btn.setEnabled(False)
        self.reveal_btn.setCursor(Qt.PointingHandCursor)

        btn_layout.addWidget(self.next_song_btn, 1)
        btn_layout.addWidget(self.pause_btn, 1)
        btn_layout.addWidget(self.reveal_btn, 1)
        layout.addLayout(btn_layout)

        # Footer (&& verhindert Qt-Mnemonic-Unterstrich)
        self.settings_btn = QPushButton()
        self.settings_btn.setObjectName("ghostButton")
        self.settings_btn.setCursor(Qt.PointingHandCursor)
        self.settings_btn.clicked.connect(self.back_to_settings.emit)
        layout.addWidget(self.settings_btn, alignment=Qt.AlignCenter)

        # Aufklappbares Aktivitätsprotokoll auch während des Quiz
        log_card = QFrame()
        log_card.setObjectName("card")
        log_layout = QVBoxLayout(log_card)
        log_layout.setContentsMargins(14, 10, 14, 10)
        log_layout.setSpacing(8)

        log_header = QHBoxLayout()
        log_header.setSpacing(8)
        self.log_toggle_btn = QPushButton()
        self.log_toggle_btn.setObjectName("ghostButton")
        self.log_toggle_btn.setCheckable(True)
        self.log_toggle_btn.setChecked(False)
        self.log_toggle_btn.setCursor(Qt.PointingHandCursor)
        self.log_toggle_btn.setStyleSheet(
            "text-align: left; padding: 2px 2px; font-size: 11px; font-weight: 700; letter-spacing: 1px; color: #E5E7EB;"
        )
        self.log_toggle_btn.toggled.connect(self._toggle_log_box)

        self.clear_log_btn = QPushButton()
        self.clear_log_btn.setObjectName("smallButton")
        self.clear_log_btn.setCursor(Qt.PointingHandCursor)
        self.clear_log_btn.setVisible(False)
        self.clear_log_btn.clicked.connect(self.clear_log_requested.emit)

        log_header.addWidget(self.log_toggle_btn)
        log_header.addStretch(1)
        log_header.addWidget(self.clear_log_btn)
        log_layout.addLayout(log_header)

        self.debug_output = QTextEdit()
        self.debug_output.setObjectName("logOutput")
        self.debug_output.setReadOnly(True)
        self.debug_output.setMinimumHeight(95)
        self.debug_output.setMaximumHeight(145)
        self.debug_output.setVisible(False)
        log_layout.addWidget(self.debug_output)

        layout.addWidget(log_card)

    def _toggle_log_box(self, checked: bool):
        self.debug_output.setVisible(checked)
        self.clear_log_btn.setVisible(checked)
        prefix = "▾" if checked else "▸"
        self.log_toggle_btn.setText(t("game.log_toggle", prefix=prefix))

    def append_log(self, line: str):
        self.debug_output.append(line)

    def clear_log(self):
        self.debug_output.clear()

    def set_round_count(self, count: int):
        self._round_count = count
        self.round_label.setText(t("game.round", count=count))

    def set_queue_count(self, count: int, total: Optional[int] = None):
        if total is not None:
            self.queue_size = total
        self._queue_count = count
        self.queue_label.setText(t("game.buffer", count=count, total=self.queue_size))

    def set_paused(self, paused: bool):
        self._is_paused = paused
        self.pause_btn.setText(t("game.btn.resume") if paused else t("game.btn.pause"))
        set_widget_property(self.pause_btn, "paused", "true" if paused else "false")

    def set_revealed(self, revealed: bool):
        set_widget_property(self.result_frame, "revealed", "true" if revealed else "false")

    def retranslate_ui(self):
        """Aktualisiert alle Texte auf der Spielseite sofort in der aktiven Sprache."""
        self.round_label.setText(t("game.round", count=self._round_count))
        self.queue_label.setText(t("game.buffer", count=self._queue_count, total=self.queue_size))
        self.next_song_btn.setText(t("game.btn.next"))
        self.pause_btn.setText(t("game.btn.resume") if self._is_paused else t("game.btn.pause"))
        self.reveal_btn.setText(t("game.btn.reveal"))
        self.settings_btn.setText(t("game.btn.back"))
        prefix = "▾" if self.log_toggle_btn.isChecked() else "▸"
        self.log_toggle_btn.setText(t("game.log_toggle", prefix=prefix))
        self.clear_log_btn.setText(t("settings.clear_log"))
        if not self.player_info.text():
            self.player_info.setText(t("game.player_info_empty"))
        if not self.info_label.text():
            self.info_label.setText(t("game.status.init"))

        if self._card_mode == "solution" and self._last_track is not None:
            self.show_solution_card(self._last_track)
        elif self._card_mode == "mystery":
            self.show_mystery_card()
        else:
            self.show_idle_card()

    def show_idle_card(self):
        self._card_mode = "idle"
        self._last_track = None
        self.set_revealed(False)
        self.result_label.setText(
            "<div style='color:#9CA3AF; font-size:14px; line-height:1.5;'>"
            "<div style='font-size:44px; color:#E5A00D; font-weight:700; margin-bottom:10px;'>♪</div>"
            f"{html.escape(t('game.card.idle'))}"
            "</div>"
        )

    def show_mystery_card(self):
        self._card_mode = "mystery"
        self._last_track = None
        self.set_revealed(False)
        self.result_label.setText(
            "<div style='text-align:center;'>"
            "<div style='font-size:74px; font-weight:800; color:#E5A00D; line-height:1.0;'>?</div>"
            "<div style='margin-top:14px; font-size:15px; color:#D1D5DB; font-weight:600;'>"
            f"{t('game.card.mystery_title')}"
            "</div>"
            "<div style='margin-top:6px; font-size:12px; color:#6B7280;'>"
            f"{html.escape(t('game.card.mystery_hint'))}"
            "</div>"
            "</div>"
        )

    def show_solution_card(self, track: TrackInfo):
        self._card_mode = "solution"
        self._last_track = track
        self.set_revealed(True)
        unknown_txt = t("common.unknown")
        safe_artist = html.escape(track.display_artist or unknown_txt)
        safe_album = html.escape(track.display_album or unknown_txt)
        safe_title = html.escape(track.title or unknown_txt)
        year_val = track.display_year
        safe_year = html.escape(str(year_val)) if year_val is not None else "—"

        if track.year_source == "itunes":
            if track.tag_year is not None and track.original_year != track.tag_year:
                source_text = t("game.reveal.source_itunes_diff", tag_year=track.tag_year)
            else:
                source_text = t("game.reveal.source_itunes")
            source_color = "#22C55E"
        elif track.year_source == "tag":
            source_text = t("game.reveal.source_tag")
            source_color = "#6B7280"
        else:
            source_text = t("game.reveal.source_unknown")
            source_color = "#6B7280"

        if track.metadata_source == "itunes":
            source_text += t("game.reveal.sampler_itunes")
            source_color = "#22C55E"

        cell_style = (
            "font-family:'Segoe UI','Inter',sans-serif; "
            "font-size:17px; font-weight:700; color:#F3F4F6; "
            "vertical-align:top;"
        )
        label_style = cell_style + " padding-right:12px; white-space:nowrap;"

        self.result_label.setText(
            "<div style='text-align:center;'>"
            f"<div style='font-size:40px; font-weight:800; color:#E5A00D; letter-spacing:1px;'>"
            f"{safe_year}</div>"
            f"<div style='margin-top:4px; font-size:11px; color:{source_color}; font-weight:600;'>"
            f"{html.escape(source_text)}</div>"
            "<table align='center' cellspacing='0' cellpadding='6' style='margin-top:20px; text-align:left;'>"
            "<tr>"
            f"<td style=\"{label_style}\">{html.escape(t('game.reveal.label_band'))}</td>"
            f"<td style=\"{cell_style}\">{safe_artist}</td>"
            "</tr>"
            "<tr>"
            f"<td style=\"{label_style}\">{html.escape(t('game.reveal.label_album'))}</td>"
            f"<td style=\"{cell_style}\">{safe_album}</td>"
            "</tr>"
            "<tr>"
            f"<td style=\"{label_style}\">{html.escape(t('game.reveal.label_track'))}</td>"
            f"<td style=\"{cell_style}\">{safe_title}</td>"
            "</tr>"
            "</table>"
            "</div>"
        )
