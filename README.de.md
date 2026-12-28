# Plexster

🇬🇧 [English](README.md) | 🇩🇪 Deutsch

**Plexster** ist ein Desktop-Musik-Quiz im Hitster-Stil für deinen **Plex Media Server** (lokal im Heimnetz oder über das Internet) oder einen **lokalen Musik-Ordner** – geschrieben in Python mit PySide6, PlexAPI und Mutagen. Die Kernlogik ist sauber von der Oberfläche getrennt (`core/`, `providers/`, `ui/`), damit sie perspektivisch auch in einer mobilen App wiederverwendet werden kann.

---

## Features

- **Zweisprachige Oberfläche (Deutsch & Englisch):**
  - Live-Umschaltung zwischen **Deutsch** und **English** direkt in den **Einstellungen** (ohne Neustart).
  - Erkennt beim ersten Start automatisch die Systemsprache (`de_*` → Deutsch, sonst Englisch).
  - Speichert die gewählte Sprache dauerhaft lokal in `config.json`.
- **Unterstützte Musikquellen:**
  - **Lokaler Ordner:** Scant einen gewählten Ordner inkl. aller Unterordner nach `MP3`, `FLAC`, `M4A`, `OGG` und `WAV` und liest die Metadaten über `mutagen` ein (mit Dateinamen-Fallback).
  - **Plex-Server (lokal & über das Internet):** Unterstützt alle Musik-Mediatheken (`artist`) eigener und von Freunden freigegebener Plex-Server – per PIN-Login oder manueller Server-URL + Token.
- **Direkte PC-Wiedergabe & Plex-Clients:**
  - **`Dieser PC (Lokal)`** ist immer als erstes Abspielgerät verfügbar und spielt lokale Dateien sowie Plex-Streams direkt über `PySide6.QtMultimedia` in der App ab.
  - Zusätzlich werden **Sonos-Lautsprecher**, **Remote-Plex-Player** und **lokale Plex-Clients** dedupliziert erkannt.
- **Wiedergabe-Steuerung:**
  - **Nächster Song**, **Pause / Fortsetzen** (lokal via `QMediaPlayer` und auf externen Plex-Clients mit `mtype="music"`) und **Auflösen**.
- **Online-Jahresprüfung (`iTunes → MusicBrainz`):**
  - Fragt standardmäßig zuerst die kostenlose **Apple iTunes Search API** und bei fehlendem Treffer oder Erreichen des Limits automatisch die kostenlose **[MusicBrainz API](https://musicbrainz.org)** als Fallback ab.
  - Die Reihenfolge lässt sich in den **Einstellungen** umschalten (`iTunes → MusicBrainz (Empfohlen)` oder `MusicBrainz → iTunes`).
  - Schutz vor generischen Tags: Dateien mit Platzhaltern wie `V.A.`, `Various Artists`, `Unbekannt` oder Titeln wie `Track 01`, `Track 10`, `AudioTrack …` werden automatisch übersprungen, damit keine fremden Band-/Album-Daten übernommen werden.
  - Streng eingehaltene Rate-Limits:
    - **iTunes:** Serialisiert via `threading.Lock`, **Sliding-Window-Limit max. 20 Anfragen / 60 Sek.** und mind. **3,1 Sek.** End-zu-Start-Abstand.
    - **MusicBrainz:** Serialisiert via `threading.Lock`, eindeutiger `User-Agent`, mind. **1,5 Sek.** End-zu-Start-Abstand, **1 automatischer Retry nach 2,5 Sek.** bei `HTTP 503`/`429` sowie Cooldown erst nach fehlgeschlagenem Retry.
  - Reines In-Memory-Caching (keine API-Daten im Repository) und vollständiger Offline-Fallback auf lokale Metadaten.
  - Klare **Quellenanzeige in der Auflösung:** Zeigt direkt unter dem Jahr an, ob es `Jahr über iTunes`, `Jahr über MusicBrainz` oder `Jahr aus Metadaten` ist (inkl. Vergleich zum Tag-Jahr, falls abweichend).
  - Beim Ausführen im Terminal (z. B. in VS Code) gibt Plexster für jeden geladenen Song aus, über welchen Dienst die Daten kamen.
- **Aufgeräumte Einstellungen & eindeutiger Verbindungsstatus:**
  - Sprache, Online-Reihenfolge, Plex-Login, Server-Auswahl und Zugangsdaten liegen zentral im **Einstellungen**-Dialog.
  - Ein eindeutiger **Verbindungsstatus-Button** im Bereich *1 • QUELLE* zeigt `Verbinden`, grün `Verbunden` oder rot `Einstellungen prüfen` (öffnet beim Klick direkt den Einstellungs-Dialog).
  - Ist Plex deaktiviert, bleibt `Plex-Server` im Quellen-Umschalter ausgegraut sichtbar und öffnet beim Klick direkt die Einstellungen.
- **Lade-Status:** Beim Abrufen der Plex-Mediatheken und Abspielgeräte zeigen beide Zeilen klar `Lädt …` bzw. `Lade Mediatheken …` an.
- **Zufallswiedergabe ohne direkte Wiederholungen:** Mischt die Quelle und spielt Songs erst erneut, wenn alle Titel einmal durch sind.
- **Modernes Dark-Mode-UI:** Plex-Farbschema, einheitliche Auflösungs-Typografie (`Band:`, `Album:`, `Track:`), Rundenzähler, Puffer-Badge und Live-Aktivitätsprotokoll.

---

## Projektstruktur

```text
plexster/
├── plexster.py              # Schlanker Einstiegspunkt
├── core/                    # GUI-unabhängige Kernlogik (wiederverwendbar z. B. für Mobile)
│   ├── i18n.py              # Übersetzungshelfer & Systemsprachen-Erkennung
│   ├── locales/             # Sprachkataloge (de.py, en.py)
│   ├── config.py            # Laden/Speichern von config.json + Env-Fallback
│   ├── models.py            # TrackInfo, MusicLibrary, PlexServerInfo, PlayerDevice
│   ├── itunes.py            # Apple iTunes Search API (Sliding-Window 20/Min. + Lock)
│   ├── musicbrainz.py       # MusicBrainz API (Lock, 1,5s Abstand, 1x Retry, Cooldown)
│   ├── metadata_enricher.py # Orchestriert iTunes <-> MusicBrainz -> Tag + Terminal-Log
│   └── quiz_engine.py       # Shuffle ohne Wiederholungen, Pufferung & Thread-Steuerung
├── providers/               # GUI-unabhängige Musikquellen
│   ├── base.py              # Abstrakte MusicProvider-Schnittstelle
│   ├── plex_provider.py     # Plex-PIN-Login, Account-Server, Mediatheken & Clients
│   └── local_provider.py    # Lokaler Ordner-Scan via mutagen
└── ui/                      # PySide6-Desktop-Oberfläche
    ├── main_window.py       # Hauptfenster (verbindet UI, Player & QuizEngine)
    ├── settings_page.py     # Startbildschirm (Quelle, Quiz-Optionen, Lade-Status & Protokoll)
    ├── settings_dialog.py   # Einstellungen (Sprache, Reihenfolge, PIN-Login, Hilfe)
    ├── game_page.py         # Quiz-Ansicht mit Pause/Fortsetzen, Hero-Karte & Jahresquelle
    ├── local_player.py      # Lokale Audio-Wiedergabe via QMediaPlayer
    └── theme.py             # Dark-Mode-QSS, Icons & Custom-Widgets
```

---

## Voraussetzungen

- **Python 3.10 oder neuer**
- Für den **lokalen Modus:** ein Ordner mit Audiodateien (`MP3`, `FLAC`, `M4A`, `OGG`, `WAV`)
- Für den **Plex-Modus:** ein Plex-Account (für PIN-Login) **oder** Server-URL + `X-Plex-Token`

---

## Installation

### Option A: Fertige Windows-EXE herunterladen (Empfohlen)

Windows-Nutzer können die fertige `Plexster.exe` oder das portable `.zip`-Archiv direkt auf der [GitHub-Releases](https://github.com/Stonerrock/plexster/releases)-Seite herunterladen – ganz ohne Python-Installation.

### Option B: Aus dem Quellcode starten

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

## Mit Plex verbinden

Öffne in Plexster oben rechts **„Einstellungen“** und aktiviere **„Plex Media Server aktivieren“**:

1. **Plex-Login per PIN (Empfohlen / auch für Freunde):**
   - Klicke auf **„Mit Plex-Account anmelden (PIN)“**.
   - Öffne [https://plex.tv/link](https://plex.tv/link) (oder nutze den Button **„plex.tv/link öffnen“**) und gib den angezeigten 4-stelligen Code ein.
   - Nach der Bestätigung speichert Plexster den Token lokal, lädt alle eigenen und von Freunden freigegebenen Server ins Dropdown **„Plex-Server“** und wählt automatisch die passende Verbindung (lokal im Heimnetz oder verschlüsselt übers Internet).

2. **Manuelle Eingabe (Server-URL + Plex-Token):**
   - **Lokal / per VPN (am sichersten für privat):** Im Heimnetz oder bei aktiver VPN-Verbindung einfach die lokale IP-Adresse (z. B. `http://192.168.x.x:32400`) samt `X-Plex-Token` eintragen.
   - **Extern über das Internet:** Wenn auf dem Server Fernzugriff aktiv ist, die externe Adresse (z. B. `https://<deine-domain>:32400` oder `*.plex.direct`) samt `X-Plex-Token` eintragen.

> **Wo finde ich mein Plex-Token manuell?**  
> Öffne die Plex-Web-App im Browser, wähle ein beliebiges Medium → **⋮ → Medieninfos anzeigen → XML anzeigen** und kopiere den Wert hinter `X-Plex-Token=` aus der URL.

---

## Konfiguration (`config.json`)

Alle Einstellungen werden ausschließlich lokal in `config.json` gespeichert (durch `.gitignore` ausgeschlossen). Als Vorlage dient `config.example.json`:

```json
{
  "url": "http://localhost:32400",
  "token": "DEIN-PLEX-TOKEN-HIER",
  "queue_size": 3,
  "source_mode": "plex",
  "local_folder": "",
  "musicbrainz_enabled": false,
  "plex_enabled": true,
  "plex_server_id": "",
  "plex_server_name": "",
  "year_lookup_order": "itunes_first",
  "language": ""
}
```

- `language`: `"de"`, `"en"` oder `""` (automatische Erkennung der Systemsprache beim Start).
- `url` / `token`: Adresse und `X-Plex-Token` (alternativ per Umgebungsvariablen `PLEX_URL` / `PLEX_TOKEN`).
- `plex_server_id` / `plex_server_name`: Automatisch gesetzt beim PIN-Login mit ausgewähltem Account-Server.
- `queue_size`: Anzahl vorgeladener Songs im Puffer (`1`–`10`, Standard: `3`).
- `source_mode`: `"plex"` oder `"local"`.
- `local_folder`: Zuletzt gewählter lokaler Musik-Ordner.
- `musicbrainz_enabled`: Aktiviert die Online-Jahresprüfung (`true`/`false`).
- `year_lookup_order`: `"itunes_first"` (Standard) oder `"musicbrainz_first"`.
- `plex_enabled`: `false`, um Plex deaktiviert zu halten (nur lokaler Modus aktiv; Klick auf ausgegrautes `Plex-Server` öffnet die Einstellungen).

---

## Nutzung

```bash
python plexster.py
```

1. **Optional:** Oben rechts unter **„Einstellungen“** die Sprache wählen, Plex per PIN/URL einrichten (oder deaktivieren) und die Reihenfolge der Online-Jahresprüfung festlegen.
2. **Quelle wählen:** Zwischen **„Plex-Server“** und **„Lokaler Ordner“** umschalten.
3. **Quiz starten:** Klicke auf **„QUIZ STARTEN“**, steuere Songs mit **„Nächster Song“** / **„Pause“** / **„Fortsetzen“** und decke mit **„Auflösen“** Jahr (inkl. Quelle), **Band**, **Album** und **Track** auf.
4. **Terminal-Log (z. B. VS Code):** Für jeden gepufferten Song wird direkt im Terminal ausgegeben, ob die Daten über die **Apple iTunes Search API**, die **MusicBrainz API** oder **Lokale Metadaten** geladen wurden.

---

## Optional: Windows-EXE erstellen

Beim Pushen eines Versions-Tags nach dem Muster `v*` (z. B. `v1.2.0`) baut GitHub Actions über [`.github/workflows/release.yml`](.github/workflows/release.yml) automatisch die `Plexster.exe`, schnürt ein portables ZIP samt SHA-256-Prüfsummen und veröffentlicht das GitHub Release.

Alternativ kannst du die EXE lokal bauen:

```bash
pip install pyinstaller
pyinstaller plexster.spec
```

Die fertige Datei liegt unter `dist/Plexster.exe`. Lege bei Bedarf deine `config.json` direkt daneben ab (beide Pfade sind durch `.gitignore` geschützt).

---

## Hinweise zu externen APIs

- Die optionale Online-Jahresprüfung nutzt die kostenlose **Apple iTunes Search API** und die kostenlose Web-API von **[MusicBrainz](https://musicbrainz.org)**.
- Es werden keine abgerufenen API-Daten dauerhaft im Repository gespeichert, und alle Rate-Limits werden strikt eingehalten.
- Ohne Internetverbindung oder bei fehlenden Treffern werden automatisch die vorhandenen lokalen Metadaten verwendet.
