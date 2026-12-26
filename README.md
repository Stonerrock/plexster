# Plexster

**Plexster** ist ein Desktop-Musik-Quiz im Hitster-Stil für deinen eigenen **Plex Media Server** oder einen **lokalen Musik-Ordner** (geschrieben in Python mit PySide6, PlexAPI und Mutagen). Die Kernlogik ist sauber von der Oberfläche getrennt (`core/`, `providers/`, `ui/`), damit sie perspektivisch auch in einer mobilen App wiederverwendet werden kann.

---

## Features

- **Zwei Musikquellen:**
  - **Plex-Server:** Unterstützt alle Musik-Mediatheken (`artist`) deines Plex Media Servers.
  - **Lokaler Ordner:** Scant einen gewählten Ordner inkl. aller Unterordner nach `MP3`, `FLAC`, `M4A`, `OGG` und `WAV` und liest die Metadaten über `mutagen` ein (mit Dateinamen-Fallback).
- **Direkte PC-Wiedergabe & Plex-Clients:**
  - **`Dieser PC (Lokal)`** ist immer als erstes Abspielgerät verfügbar und spielt sowohl lokale Dateien als auch Plex-Streams direkt über `PySide6.QtMultimedia` in der App ab.
  - Zusätzlich werden **Sonos-Lautsprecher**, **Remote-Plex-Player** und **lokale Plex-Clients** dedupliziert erkannt.
- **Optionaler Originaljahr-Check (MusicBrainz):**
  - Aktiviert in den Einstellungen prüft Plexster während des Pufferns asynchron über die kostenlose MusicBrainz API (max. 1 Anfrage/Sek., sauberer `User-Agent`, Caching & Offline-Fallback) das früheste Erstveröffentlichungsjahr.
  - Bei der Auflösung wird dezent angezeigt, ob das Jahr aus den Metadaten oder von MusicBrainz stammt (inkl. Vergleich zum Tag-Jahr, falls abweichend).
- **Zufallswiedergabe ohne direkte Wiederholungen:** Mischt die gewählte Quelle und spielt Songs erst erneut, wenn alle Titel einmal durch sind.
- **Automatischer Song-Puffer:** Lädt kommende Titel im Hintergrund vor, sodass der nächste Song verzögerungsfrei startet.
- **Modernes Dark-Mode-UI:** Übersichtliche Oberfläche im Plex-Farbschema mit Quellen-Umschalter, Verbindungsstatus-Pill, Token-Toggle, Rundenzähler, Puffer-Badge und Live-Aktivitätsprotokoll.
- **Sichere Konfiguration:** Zugangsdaten werden ausschließlich lokal in `config.json` (durch `.gitignore` ausgeschlossen) oder optional über Umgebungsvariablen gespeichert.

---

## Projektstruktur

```text
plexster/
├── plexster.py              # Schlanker Einstiegspunkt
├── core/                    # GUI-unabhängige Kernlogik (wiederverwendbar z. B. für Mobile)
│   ├── config.py            # Laden/Speichern von config.json + Env-Fallback
│   ├── models.py            # TrackInfo, MusicLibrary, PlayerDevice
│   ├── musicbrainz.py       # Asynchroner Originaljahr-Lookup inkl. Rate-Limit & Cache
│   └── quiz_engine.py       # Shuffle ohne Wiederholungen, Pufferung & Thread-Steuerung
├── providers/               # GUI-unabhängige Musikquellen
│   ├── base.py              # Abstrakte MusicProvider-Schnittstelle
│   ├── plex_provider.py     # Plex Media Server & Remote-Clients
│   └── local_provider.py    # Lokaler Ordner-Scan via mutagen
└── ui/                      # PySide6-Desktop-Oberfläche
    ├── main_window.py       # Hauptfenster (verbindet UI, Player & QuizEngine)
    ├── settings_page.py     # Quellen-Tabs, Konfiguration & Protokoll
    ├── game_page.py         # Quiz-Ansicht mit Hero-Karte & Jahresquelle
    ├── local_player.py      # Lokale Audio-Wiedergabe via QMediaPlayer
    └── theme.py             # Dark-Mode-QSS, Icons & Custom-Widgets
```

---

## Voraussetzungen

- **Python 3.10 oder neuer**
- Für den Plex-Modus: erreichbarer **Plex Media Server** mit Musik-Mediathek und `X-Plex-Token`
- Für den lokalen Modus: ein Ordner mit Audiodateien (`MP3`, `FLAC`, `M4A`, `OGG`, `WAV`)

---

## Installation

1. Repository klonen:
   ```bash
   git clone https://github.com/Stonerrock/plexster.git
   cd plexster
   ```

2. Virtuelle Umgebung erstellen und aktivieren:
   ```bash
   # Windows (PowerShell)
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1

   # macOS / Linux
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. Abhängigkeiten installieren:
   ```bash
   pip install -r requirements.txt
   ```

---

## Konfiguration

1. Kopiere die Vorlage `config.example.json` nach `config.json`:
   ```bash
   # Windows (PowerShell)
   Copy-Item config.example.json config.json

   # macOS / Linux
   cp config.example.json config.json
   ```

2. Passe `config.json` bei Bedarf an (oder nutze einfach direkt die Oberfläche):
   ```json
   {
     "url": "http://localhost:32400",
     "token": "DEIN-PLEX-TOKEN-HIER",
     "queue_size": 3,
     "source_mode": "plex",
     "local_folder": "",
     "musicbrainz_enabled": false
   }
   ```
   - `url`: Adresse deines Plex Media Servers inklusive Port (Standard: `32400`).
   - `token`: Dein persönliches `X-Plex-Token`.
   - `queue_size` *(optional)*: Anzahl vorgeladener Songs im Puffer (`1`–`10`, Standard: `3`).
   - `source_mode` *(optional)*: `"plex"` oder `"local"`.
   - `local_folder` *(optional)*: Zuletzt gewählter lokaler Musik-Ordner.
   - `musicbrainz_enabled` *(optional)*: `true`, um das Original-Erscheinungsjahr automatisch bei MusicBrainz zu prüfen.

> **Wo finde ich mein Plex-Token?**  
> Öffne die Plex-Web-App im Browser, wähle ein beliebiges Medium → **⋮ → Medieninfos anzeigen → XML anzeigen** und kopiere den Wert hinter `X-Plex-Token=` aus der URL.

> **Sicherheitshinweis:**  
> `config.json` steht in der `.gitignore` und wird niemals zu GitHub hochgeladen. Alternativ können `url` und `token` auch über die Umgebungsvariablen `PLEX_URL` und `PLEX_TOKEN` gesetzt werden.

---

## Nutzung

```bash
python plexster.py
```

1. **Quelle wählen:** Oben zwischen **„Plex-Server“** und **„Lokaler Ordner“** wechseln.
   - *Plex-Server:* URL & Token prüfen, **„Mit Server verbinden“** klicken, Mediathek und Abspielgerät (z. B. **„Dieser PC (Lokal)“**, Sonos oder Plex-Client) auswählen.
   - *Lokaler Ordner:* Ordner über **„Ordner wählen…“** festlegen – als Ausgabe wird automatisch **„Dieser PC (Lokal)“** verwendet.
2. **Optional:** Checkbox **„Original-Jahr online prüfen (MusicBrainz)“** aktivieren.
3. **Quiz starten:** Klicke auf **„QUIZ STARTEN“**, spiele Songs mit **„Nächster Song“** ab und decke mit **„Auflösen“** Jahr (inkl. Quelle), Titel, Interpret und Album auf.

---

## Optional: Windows-EXE erstellen

```bash
pip install pyinstaller
pyinstaller plexster.spec
```

Die fertige Datei liegt unter `dist/Plexster.exe`. Lege bei Bedarf deine `config.json` direkt daneben ab (beide Pfade sind durch `.gitignore` geschützt).
