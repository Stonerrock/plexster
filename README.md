# Plexster

🇬🇧 English | 🇩🇪 [Deutsch](README.de.md)

**Plexster** is a Hitster-style desktop music quiz for your **Plex Media Server** (local network or over the internet) or a **local music folder** – built with Python, PySide6, PlexAPI, and Mutagen. The core logic is cleanly separated from the UI (`core/`, `providers/`, `ui/`) so it can be reused in a mobile app in the future.

---

## Features

- **Bilingual UI (English & German):**
  - Switch live between **English** and **Deutsch** inside **Settings** (no restart required).
  - Automatically detects your system language on first launch (`de_*` → German, otherwise English).
  - Persists your choice locally in `config.json`.
- **Supported Music Sources:**
  - **Local Folder:** Recursively scans any chosen folder (including subfolders) for `MP3`, `FLAC`, `M4A`, `OGG`, and `WAV`, reading tags via `mutagen` (with filename fallback).
  - **Plex Media Server (local & internet):** Supports all music libraries (`artist`) on your own servers as well as servers shared by friends – via PIN login or manual server URL + token.
- **Direct PC Playback & Plex Clients:**
  - **`This PC (Local)`** is always available as the first playback device and plays both local files and Plex streams directly inside the app via `PySide6.QtMultimedia`.
  - Automatically discovers **Sonos speakers**, **remote Plex players**, and **local Plex clients** (deduplicated).
- **Playback Controls:**
  - **Next Song**, **Pause / Resume** (local via `QMediaPlayer` and on external Plex clients via `mtype="music"`), and **Reveal**.
- **Online Original-Year Check (`iTunes → MusicBrainz`):**
  - Uses the free **Apple iTunes Search API** by default and falls back automatically to the free **[MusicBrainz API](https://musicbrainz.org)** on errors, rate limits, or missing matches.
  - Lookup order can be switched in **Settings** (`iTunes → MusicBrainz (Recommended)` or `MusicBrainz → iTunes`).
  - Generic tag guard: files with placeholder artists/titles (`V.A.`, `Various Artists`, `Unknown`, `Track 01`, `AudioTrack …`) are automatically skipped to avoid wrong matches.
  - Strict rate limits:
    - **iTunes:** Serialized with `threading.Lock`, **sliding window max. 20 requests / 60s**, and at least **3.1s** end-to-start interval.
    - **MusicBrainz:** Serialized with `threading.Lock`, clear `User-Agent`, at least **1.5s** end-to-start interval, **1 automatic retry after 2.5s** on `HTTP 503`/`429`, and cooldown only after a failed retry.
  - In-memory caching only (no API data stored in the repository) and full offline fallback to local metadata.
  - Clear **source badge on reveal:** shows `Year via iTunes`, `Year via MusicBrainz`, or `Year from metadata` (plus comparison to the tag year if older).
  - Prints which service provided each song's data directly in the terminal (e.g. VS Code).
- **Clean Settings & Clear Connection Status:**
  - Language, lookup order, Plex login, server picker, and credentials live inside the central **Settings** dialog.
  - A color-coded **connection status button** in *1 • SOURCE* shows `Connect`, green `Connected`, or red `Check settings` (clicking opens Settings).
  - When Plex is disabled, `Plex Server` stays visible in the source switcher (grayed out) and opens Settings when clicked.
- **Loading Indicators:** Both dropdowns clearly display `Loading …` / `Loading libraries …` while fetching Plex data.
- **Non-Repeating Shuffle & Preloader:** Shuffles your source without immediate repeats and preloads upcoming songs in the background.
- **Modern Dark Mode UI:** Plex-inspired palette, uniform reveal typography (`Band:`, `Album:`, `Track:`), round counter, buffer badge, and live activity log.

---

## Project Structure

```text
plexster/
├── plexster.py              # Slim entry point
├── core/                    # GUI-independent core logic (mobile-ready)
│   ├── i18n.py              # Translation helper & system language detection
│   ├── locales/             # Translation catalogs (de.py, en.py)
│   ├── config.py            # config.json load/save + env fallback
│   ├── models.py            # TrackInfo, MusicLibrary, PlexServerInfo, PlayerDevice
│   ├── itunes.py            # Apple iTunes Search API (20/min sliding window + lock)
│   ├── musicbrainz.py       # MusicBrainz API (lock, 1.5s gap, 1x retry, cooldown)
│   ├── metadata_enricher.py # Orchestrates iTunes <-> MusicBrainz -> tag + terminal log
│   └── quiz_engine.py       # Non-repeating shuffle, buffering & thread control
├── providers/               # GUI-independent music providers
│   ├── base.py              # Abstract MusicProvider interface
│   ├── plex_provider.py     # Plex PIN login, account servers, libraries & clients
│   └── local_provider.py    # Recursive local folder scanner via mutagen
└── ui/                      # PySide6 desktop UI
    ├── main_window.py       # Main window wiring UI, playback & QuizEngine
    ├── settings_page.py     # Start screen (source, quiz options, loading & log)
    ├── settings_dialog.py   # Settings dialog (language, order, PIN login, help)
    ├── game_page.py         # Quiz view (pause/resume, hero card & year source)
    ├── local_player.py      # Local playback via QMediaPlayer
    └── theme.py             # Dark-mode QSS, icons & custom widgets
```

---

## Requirements

- **Python 3.10 or newer**
- **Local mode:** a folder containing audio files (`MP3`, `FLAC`, `M4A`, `OGG`, `WAV`)
- **Plex mode:** a Plex account (for PIN login) **or** Server URL + `X-Plex-Token`

---

## Installation

### Option A: Pre-built Windows Executable (Recommended)

Windows users can download the ready-to-run `Plexster.exe` or portable `.zip` directly from the [GitHub Releases](https://github.com/Stonerrock/plexster/releases) page – no Python installation required.

### Option B: Run from Source

1. Clone the repository:
   ```bash
   git clone https://github.com/Stonerrock/plexster.git
   cd plexster
   ```

2. Create and activate a virtual environment:
   ```bash
   # Windows (PowerShell)
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1

   # macOS / Linux
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

---

## Connecting to Plex

Open **Settings** in the top-right corner and enable **Enable Plex Media Server**:

1. **Plex PIN Login (Recommended / also for friends):**
   - Click **Sign in with Plex Account (PIN)**.
   - Open [https://plex.tv/link](https://plex.tv/link) (or click **Open plex.tv/link**) and enter the 4-character code.
   - Once confirmed, Plexster saves your token locally, loads all owned and shared servers into the **Plex Server** dropdown, and automatically picks the best connection (local LAN or encrypted remote).

2. **Manual Input (Server URL + Plex Token):**
   - **Local / via VPN (safest for private use):** On your home network or over VPN, enter your local IP address (e.g. `http://192.168.x.x:32400`) and your `X-Plex-Token`.
   - **External over the internet:** If remote access is enabled on your server, enter the external address (e.g. `https://<your-domain>:32400` or `*.plex.direct`) and your `X-Plex-Token`.

> **How do I find my Plex token manually?**  
> Open Plex Web in your browser, pick any media item → **⋮ → Get Info → View XML**, and copy the value after `X-Plex-Token=` in the URL.

---

## Configuration (`config.json`)

All settings are stored locally in `config.json` (excluded by `.gitignore`). Use `config.example.json` as a template:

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

- `language`: `"en"`, `"de"`, or `""` (auto-detect system language on startup).
- `url` / `token`: Server URL and `X-Plex-Token` (can also be supplied via `PLEX_URL` / `PLEX_TOKEN` environment variables).
- `plex_server_id` / `plex_server_name`: Automatically populated when selecting an account server after PIN login.
- `queue_size`: Number of preloaded songs in the buffer (`1`–`10`, default: `3`).
- `source_mode`: `"plex"` or `"local"`.
- `local_folder`: Last selected local music folder.
- `musicbrainz_enabled`: Enables the online original-year lookup (`true`/`false`).
- `year_lookup_order`: `"itunes_first"` (default) or `"musicbrainz_first"`.
- `plex_enabled`: `false` to keep Plex disabled (local folder mode by default; grayed `Plex Server` tab opens Settings).

---

## Usage

```bash
python plexster.py
```

1. **Optional:** Open **Settings** to pick your language, configure (or disable) Plex, and choose the online lookup order.
2. **Choose Source:** Switch between **Plex Server** and **Local Folder**.
3. **Play:** Click **START QUIZ**, control playback with **Next Song** / **Pause** / **Resume**, and click **Reveal** to display the year (with source), **Band**, **Album**, and **Track**.
4. **Terminal Log (e.g. VS Code):** Logs which service provided each buffered song (**Apple iTunes Search API**, **MusicBrainz API**, or **local metadata**).

---

## Optional: Build Windows Executable

Pushing a version tag matching `v*` (e.g. `v1.2.0`) automatically builds `Plexster.exe`, packages a portable ZIP with checksums, and publishes a GitHub Release via [`.github/workflows/release.yml`](.github/workflows/release.yml).

To build it locally instead:

```bash
pip install pyinstaller
pyinstaller plexster.spec
```

The executable will be written to `dist/Plexster.exe`. Place your `config.json` next to it if needed (both paths are gitignored).

---

## External API Notice

- The optional online original-year check uses the free **Apple iTunes Search API** and the free **[MusicBrainz](https://musicbrainz.org)** web API.
- No fetched API data is persisted in the repository, and all rate limits are strictly enforced.
- When offline or when no match is found, Plexster automatically falls back to local metadata.
