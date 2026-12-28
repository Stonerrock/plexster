# Plexster

🇬🇧 [English](README.md) | 🇩🇪 Deutsch

> **▶ Direkt im Browser testen (GitHub Pages):** [https://stonerrock.github.io/plexster/](https://stonerrock.github.io/plexster/)  
> Läuft **100 % lokal in deinem Browser** – keine Musikdateien oder Plex-Zugangsdaten werden hochgeladen.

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
├── plexster.py              # Desktop-Einstiegspunkt (PySide6)
├── plexster_web.py          # Web-UI / PWA-Einstiegspunkt (FastAPI + Uvicorn)
├── plexster.spec            # Schlanke PyInstaller-Spec für Windows-EXE
├── requirements.txt         # Desktop-Abhängigkeiten
├── requirements-web.txt     # Leichtgewichtige Web-Abhängigkeiten (ohne PySide6)
├── Dockerfile               # Docker-Image für Web-UI / PWA
├── docker-compose.yml       # Fertiges Docker- / Portainer-Setup
├── deploy/
│   └── lxc/                 # Proxmox-LXC-Installer & systemd-Unit (ohne Docker)
├── core/                    # GUI-unabhängige Kernlogik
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
├── web/                     # FastAPI-Web-UI / PWA (Handy- & Desktop-Browser)
│   ├── app.py               # REST-API, Audio-Proxy & statische PWA-Routen
│   ├── service.py           # Thread-sicherer QuizEngine-Wrapper & PIN-Login
│   └── static/              # Responsives Dark-Mode-HTML/CSS/JS, Icon & Manifest
├── docs/                    # Client-Side GitHub-Pages-Web-App (100 % offline/lokal)
│   ├── index.html           # Startseite (relative Pfade für /plexster/-Unterpfad)
│   ├── app.js               # Browser-Quiz-Engine, Audio & Einstellungs-Logik
│   ├── tags.js              # Reiner JS-Tag-Reader (MP3, FLAC, M4A, OGG, WAV)
│   ├── plex.js              # Direkter Browser-Plex-PIN-Login & HTTPS-Stream-Client
│   └── i18n.js              # Zweisprachiger DE/EN-Katalog (localStorage)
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

## Web-UI / PWA (Proxmox, NAS & Handy)

Zusätzlich zur Windows-Desktop-App bringt Plexster eine schlanke **Web-Oberfläche / PWA** (`plexster_web.py` + `web/`) mit, die exakt dieselben `core/`- und `providers/`-Module ohne `PySide6` nutzt.

- Läuft auf **iPhone, Android, Tablet und PC** direkt im Browser (per *„Zum Home-Bildschirm hinzufügen“* wie eine App nutzbar).
- Unterstützt sowohl **Audio-Wiedergabe direkt im Browser** (lokale Dateien & geproxyte Plex-Streams – dein Plex-Token bleibt auf dem Server) als auch die **Steuerung von Sonos- & Plex-Clients**.
- Inkl. DE/EN-Live-Umschaltung, Plex-PIN-Login, Ordner-Browser, Online-Jahresprüfung und Auflösungs-Karte.

### Option A: Proxmox LXC (ohne Docker – am ressourcensparendsten)

Empfohlene LXC-Größe: **Debian 12** oder **Ubuntu 22.04+**, `1 vCPU`, `512 MB RAM`, `2–4 GB` Speicher.

Im LXC ausführen, um Plexster als `systemd`-Dienst zu installieren (oder später zu aktualisieren):

```bash
curl -fsSL https://raw.githubusercontent.com/Stonerrock/plexster/main/deploy/lxc/install-lxc.sh | sudo bash
```

Danach im Browser öffnen: `http://<lxc-ip>:8080`

Wichtige Befehle:
- Status prüfen: `systemctl status plexster-web`
- Live-Logs: `journalctl -u plexster-web -f`
- Konfiguration: `/var/lib/plexster/config.json`
- Umgebungsvariablen (Port, optional `PLEXSTER_MUSIC_ROOT`): `/etc/default/plexster`
- Aktualisieren: `sudo bash /opt/plexster/deploy/lxc/install-lxc.sh`

*(Optional: Einen Musik-Ordner vom NAS z. B. nach `/mnt/music` mounten und in `/etc/default/plexster` die Zeile `PLEXSTER_MUSIC_ROOT=/mnt/music` aktivieren.)*

### Option B: Docker / Portainer (Proxmox-Docker-VM oder NAS)

Multi-Arch-Images (`linux/amd64`, `linux/arm64`) werden bei `v*`-Releases automatisch über [`.github/workflows/docker.yml`](.github/workflows/docker.yml) in **GitHub Packages (GHCR)** veröffentlicht.

```yaml
services:
  plexster:
    image: ghcr.io/stonerrock/plexster:latest
    container_name: plexster
    ports:
      - "8080:8080"
    volumes:
      - ./data:/data
      # Optional: lokalen / NAS-Musik-Ordner schreibgeschützt einbinden
      # - /path/to/your/music:/music:ro
    environment:
      - PLEXSTER_PORT=8080
      - PLEXSTER_CONFIG_PATH=/data/config.json
      - PLEXSTER_MUSIC_ROOT=/music
      - TZ=Europe/Berlin
    restart: unless-stopped
```

Starten mit `docker compose up -d` (oder `docker compose up -d --build` für lokalen Build aus der `Dockerfile`) und dann `http://<host-ip>:8080` öffnen.

> **PWA-Tipp:** Für die volle Homescreen-Installation als eigenständige App auf iOS/Android empfiehlt sich **HTTPS** (z. B. über Nginx Proxy Manager, Caddy oder Traefik vor Port `8080`).

### Option C: Öffentliche Client-Side-Web-App (GitHub Pages)

Der Ordner `docs/` enthält eine reine HTML/CSS/JS-Version von Plexster ohne Build-System für **GitHub Pages** (`https://stonerrock.github.io/plexster/`). Sie sendet **keine externen Metadaten-Anfragen** (kein iTunes / MusicBrainz), sondern nutzt ausschließlich lokale Audio-Tags sowie optional den eigenen Plex-Server per PIN-Login über HTTPS/`*.plex.direct` – ohne Server-Traffic und ohne Upload.

> **Offline-Tipp für Originaljahre:** Einmalig das kostenlose **[MusicBrainz Picard](https://picard.musicbrainz.org/)** über die eigene Musiksammlung laufen lassen – Picard schreibt `originaldate` / `TDOR` direkt in die Dateien, und Plexster liest diesen Tag automatisch bevorzugt offline aus.

Einmalig auf GitHub aktivieren: **Settings → Pages → Build and deployment → Deploy from a branch → Branch: `main`, Folder: `/docs` → Save**.

---

## Optional: Windows-EXE erstellen

Beim Pushen eines Versions-Tags nach dem Muster `v*` (z. B. `v1.2.0`) baut GitHub Actions über [`.github/workflows/release.yml`](.github/workflows/release.yml) automatisch die verschlankte `Plexster.exe` (ohne ungenutzte Qt-Module, Plugins & Übersetzungen), schnürt ein portables ZIP samt SHA-256-Prüfsummen und veröffentlicht das GitHub Release.

Alternativ kannst du die EXE lokal bauen:

```bash
pip install pyinstaller
pyinstaller plexster.spec
```

Die fertige Datei liegt unter `dist/Plexster.exe`. Lege bei Bedarf deine `config.json` direkt daneben ab (beide Pfade sind durch `.gitignore` geschützt).

---

## Hinweise zu externen APIs

- Die optionale Online-Jahresprüfung in der **Desktop-** und **Proxmox-/Docker-Variante** ist ein **echtes Opt-in** (standardmäßig aus; ohne gesetzten Haken gehen auch bei Samplern keine externen Anfragen raus). Sie nutzt die kostenlose **Apple iTunes Search API** und die kostenlose Web-API von **[MusicBrainz](https://musicbrainz.org)**.
- Die **GitHub-Pages-Version** (`docs/`) ruft überhaupt keine externen Metadaten-APIs auf, sondern nutzt ausschließlich eingebettete Tags / Plex-Metadaten.
- Es werden keine abgerufenen API-Daten dauerhaft im Repository gespeichert, und alle Rate-Limits werden strikt eingehalten.
- Ohne Internetverbindung oder bei fehlenden Treffern werden automatisch die vorhandenen lokalen Metadaten verwendet.
