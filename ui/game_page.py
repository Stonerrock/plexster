import html

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.models import TrackInfo
from ui.theme import set_widget_property


class GamePage(QWidget):
    """Spieloberfläche mit Pause/Fortsetzen, Status-Badges und einheitlicher Auflösungs-Optik."""

    back_to_settings = Signal()

    def __init__(self, queue_size: int = 3):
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

        # Aktive Ausgabe & Quelle
        self.player_info = QLabel("Ausgabe: -  •  Quelle: -")
        self.player_info.setObjectName("metaText")
        self.player_info.setWordWrap(True)
        layout.addWidget(self.player_info)

        divider = QFrame()
        divider.setObjectName("divider")
        layout.addWidget(divider)

        # Status-Zeile
        self.info_label = QLabel("Initialisiere Quelle...")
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

        self.next_song_btn = QPushButton("Nächster Song")
        self.next_song_btn.setObjectName("actionBlue")
        self.next_song_btn.setFixedHeight(56)
        self.next_song_btn.setEnabled(False)
        self.next_song_btn.setCursor(Qt.PointingHandCursor)

        self.pause_btn = QPushButton("Pause")
        self.pause_btn.setObjectName("pauseButton")
        self.pause_btn.setProperty("paused", "false")
        self.pause_btn.setFixedHeight(56)
        self.pause_btn.setEnabled(False)
        self.pause_btn.setCursor(Qt.PointingHandCursor)

        self.reveal_btn = QPushButton("Auflösen")
        self.reveal_btn.setObjectName("primaryGold")
        self.reveal_btn.setFixedHeight(56)
        self.reveal_btn.setEnabled(False)
        self.reveal_btn.setCursor(Qt.PointingHandCursor)

        btn_layout.addWidget(self.next_song_btn, 1)
        btn_layout.addWidget(self.pause_btn, 1)
        btn_layout.addWidget(self.reveal_btn, 1)
        layout.addLayout(btn_layout)

        # Footer (&& verhindert Qt-Mnemonic-Unterstrich)
        self.settings_btn = QPushButton("← Beenden && Einstellungen")
        self.settings_btn.setObjectName("ghostButton")
        self.settings_btn.setCursor(Qt.PointingHandCursor)
        self.settings_btn.clicked.connect(self.back_to_settings.emit)
        layout.addWidget(self.settings_btn, alignment=Qt.AlignCenter)

    def set_paused(self, paused: bool):
        self.pause_btn.setText("Fortsetzen" if paused else "Pause")
        set_widget_property(self.pause_btn, "paused", "true" if paused else "false")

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

    def show_solution_card(self, track: TrackInfo):
        self.set_revealed(True)
        safe_artist = html.escape(track.display_artist or "Unbekannt")
        safe_album = html.escape(track.display_album or "Unbekannt")
        safe_title = html.escape(track.title or "Unbekannt")
        year_val = track.display_year
        safe_year = html.escape(str(year_val)) if year_val is not None else "—"

        if track.year_source == "musicbrainz":
            if track.tag_year is not None and track.original_year != track.tag_year:
                source_text = f"Jahr über MusicBrainz  •  Tag: {track.tag_year}"
            else:
                source_text = "Jahr über MusicBrainz"
            source_color = "#22C55E"
        elif track.year_source == "itunes":
            if track.tag_year is not None and track.original_year != track.tag_year:
                source_text = f"Jahr über iTunes  •  Tag: {track.tag_year}"
            else:
                source_text = "Jahr über iTunes"
            source_color = "#22C55E"
        elif track.year_source == "tag":
            source_text = "Jahr aus Metadaten"
            source_color = "#6B7280"
        else:
            source_text = "Kein Erscheinungsjahr in Metadaten"
            source_color = "#6B7280"

        meta_src = track.metadata_source or ("musicbrainz" if track.metadata_from_musicbrainz else "")
        if meta_src == "itunes":
            source_text += "  •  Sampler-Infos über iTunes"
            source_color = "#22C55E"
        elif meta_src == "musicbrainz":
            source_text += "  •  Sampler-Infos über MusicBrainz"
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
            f"<td style=\"{label_style}\">Band:</td>"
            f"<td style=\"{cell_style}\">{safe_artist}</td>"
            "</tr>"
            "<tr>"
            f"<td style=\"{label_style}\">Album:</td>"
            f"<td style=\"{cell_style}\">{safe_album}</td>"
            "</tr>"
            "<tr>"
            f"<td style=\"{label_style}\">Track:</td>"
            f"<td style=\"{cell_style}\">{safe_title}</td>"
            "</tr>"
            "</table>"
            "</div>"
        )
