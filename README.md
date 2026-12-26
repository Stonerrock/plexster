# Plexster

**Plexster** ist ein Desktop-Musik-Quiz im Hitster-Stil für deinen eigenen **Plex Media Server** (geschrieben in Python mit PySide6 und PlexAPI). Wähle einfach eine Musik-Mediathek und ein Abspielgerät (Sonos, Remote- oder lokaler Plex-Client) aus, spiele zufällige Songs ohne direkte Wiederholung ab und löse anschließend Interpret, Titel, Album und Erscheinungsjahr auf.

---

## Features

- **Flexible Mediathek-Auswahl:** Unterstützt alle Musik-Mediatheken (`artist`) deines Plex Media Servers.
- **Breite Player-Unterstützung:** Erkennt **Sonos-Lautsprecher**, **Remote-Plex-Player** sowie **lokale Plex-Clients** (dedupliziert).
- **Zufallswiedergabe ohne direkte Wiederholungen:** Mischt deine Mediathek und spielt Songs erst dann erneut, wenn alle Titel einmal durch sind.
- **Automatischer Song-Puffer:** Lädt kommende Titel im Hintergrund vor, sodass der nächste Song verzögerungsfrei startet.
- **Klare Auflösung:** Zeigt auf Knopfdruck **Jahr**, **Titel**, **Interpret** und (falls abweichend) das **Album** an – sicher formatiert auch bei Sonderzeichen.
- **Modernes Dark-Mode-UI:** Übersichtliche Oberfläche im Plex-Farbschema mit Verbindungsstatus-Anzeige, Token-Toggle, Rundenzähler, Puffer-Badge und Live-Aktivitätsprotokoll.
- **Sichere Konfiguration:** Zugangsdaten werden ausschließlich lokal in `config.json` (durch `.gitignore` ausgeschlossen) oder optional über Umgebungsvariablen gespeichert.

---

## Voraussetzungen

- **Python 3.10 oder neuer**
- Ein erreichbarer **Plex Media Server** mit mindestens einer Musik-Mediathek
- Dein **X-Plex-Token**
- Mindestens ein aktives **Abspielgerät** (z. B. Plex-App, Plexamp, Sonos-Lautsprecher)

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

2. Trage in `config.json` die URL deines Plex-Servers und dein Token ein:
   ```json
   {
     "url": "http://localhost:32400",
     "token": "DEIN-PLEX-TOKEN-HIER",
     "queue_size": 3
   }
   ```
   - `url`: Adresse deines Plex Media Servers inklusive Port (Standard: `32400`).
   - `token`: Dein persönliches `X-Plex-Token`.
   - `queue_size` *(optional)*: Anzahl vorgeladener Songs im Puffer (zwischen `1` und `10`, Standard: `3`).

> **Wo finde ich mein Plex-Token?**  
> Öffne die Plex-Web-App im Browser, wähle ein beliebiges Medium → **⋮ → Medieninfos anzeigen → XML anzeigen** und kopiere den Wert hinter `X-Plex-Token=` aus der URL.

> **Sicherheitshinweis:**  
> `config.json` steht in der `.gitignore` und wird niemals zu GitHub hochgeladen. Alternativ kannst du die Werte auch über die Umgebungsvariablen `PLEX_URL` und `PLEX_TOKEN` bereitstellen (Fallback, wenn Felder in `config.json` fehlen oder leer sind).

---

## Nutzung

Starte Plexster über:

```bash
python plexster.py
```

1. **Verbinden:** Prüfe Server-URL und Plex-Token und klicke auf **„Mit Server verbinden“**.
2. **Auswählen:** Wähle unter *Quiz-Konfiguration* die gewünschte **Musik-Mediathek** und das **Abspielgerät** (bei Bedarf **„Listen aktualisieren“**).
3. **Quiz starten:** Klicke auf **„QUIZ STARTEN“**. Plexster scannt die Mediathek und füllt den Song-Puffer.
4. **Spielen & Raten:** Starte mit **„Nächster Song“** den Track und decke nach dem Raten mit **„Auflösen“** Jahr, Titel, Interpret und Album auf.

---

## Optional: Windows-EXE erstellen

Falls du eine eigenständige `.exe` bauen möchtest, installiere PyInstaller und nutze die mitgelieferte Spec-Datei:

```bash
pip install pyinstaller
pyinstaller plexster.spec
```

Die fertige Datei liegt anschließend unter `dist/Plexster.exe`. Lege bei Bedarf deine `config.json` direkt daneben ab (beide Pfade sind durch `.gitignore` geschützt).

---

## Hinweise

- Alle Spiel- und Verbindungseinstellungen werden beim Verbinden lokal in `config.json` gespeichert.
- Die Wiedergabe hängt davon ab, dass das gewählte Abspielgerät im Plex-Ökosystem erreichbar ist und Remote-Steuerung unterstützt.
