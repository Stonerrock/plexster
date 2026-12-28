/* Bilingual DE/EN catalog for Plexster GitHub Pages Web-App. */
(() => {
  "use strict";

  const STORAGE_KEY = "plexster_pages_lang";

  const CATALOGS = {
    de: {
      "app.window_title": "Plexster – Browser Musik-Quiz",
      "app.subtitle": "Client-Side Musik-Quiz für lokale Ordner & Plex",
      "app.subtitle_local": "Lokales Browser Musik-Quiz",
      "app.privacy_badge": "100 % lokal im Browser – keine Musikdateien oder Zugangsdaten werden hochgeladen.",
      "common.unknown": "Unbekannt",
      "common.unknown_year": "unbekannt",
      "common.loading_badge": "Lädt …",

      "server.owned": "{name} (Eigener Server)",
      "server.shared_by": "{name} (Freigegeben von {owner})",
      "server.shared": "{name} (Freigegeben)",
      "server.saved": "{name} (Gespeichert)",

      "settings.open_btn": "Einstellungen",
      "settings.status.idle": "Nicht verbunden",
      "settings.status.connecting": "Verbinde …",
      "settings.status.connected_server": "Verbunden: {name}",
      "settings.status.folder": "Ausgewählt: {count} Songs",
      "settings.status.no_folder": "Keine Musik gewählt",
      "settings.status.connection_failed": "Verbindung fehlgeschlagen",

      "settings.section.source": "1  •  QUELLE",
      "settings.tab.local": "Lokaler Ordner",
      "settings.tab.plex": "Plex-Server",
      "settings.tab.plex_disabled_tip": "Plex ist deaktiviert – klicken zum Öffnen der Einstellungen",

      "settings.local.folder_label": "Musik vom eigenen Gerät",
      "settings.local.choose_folder_btn": "Ordner wählen…",
      "settings.local.choose_files_btn": "Audiodateien wählen…",
      "settings.local.none_selected": "Noch kein Ordner oder keine Audiodateien ausgewählt.",
      "settings.local.selected_summary": "{name}  •  {count} unterstützte Audiodatei(en)",
      "settings.local.hint": "Unterstützt MP3, FLAC, M4A, OGG und WAV. Alles bleibt lokal auf deinem Gerät – kein Upload!",

      "settings.plex.summary_connected": "Verbunden mit {name}  ({mode})",
      "settings.plex.summary_account_mode": "Plex-Account",
      "settings.plex.summary_account": "Account-Server: {name}",
      "settings.plex.summary_url": "Server: {url}",
      "settings.plex.summary_missing": "Richte in den Einstellungen den Plex-PIN-Login oder Zugangsdaten ein.",
      "settings.connect.idle": "Verbinden",
      "settings.connect.connecting": "Verbinde …",
      "settings.connect.connected": "Verbunden",
      "settings.connect.error": "Einstellungen prüfen",

      "settings.section.quiz": "2  •  QUIZ-KONFIGURATION",
      "settings.refresh_btn": "Listen aktualisieren",
      "settings.refresh_btn_loading": "Lädt …",
      "settings.library_label": "Musik-Mediathek",
      "settings.library_placeholder_idle": "Zuerst mit Server verbinden...",
      "settings.library_placeholder_loading": "Lade Mediatheken …",
      "settings.library_placeholder_empty": "Keine Mediathek geladen",
      "settings.queue_size_label": "Puffergröße",
      "settings.online_check": "Original-Jahr online prüfen (iTunes / MusicBrainz)",
      "settings.online_check_tip": "Prüft beim Puffern asynchron das früheste Erstveröffentlichungsjahr (Standard: iTunes → MusicBrainz).",

      "settings.section.log": "AKTIVITÄTSPROTOKOLL",
      "settings.clear_log": "Leeren",
      "settings.start_btn": "QUIZ STARTEN",
      "web.pwa_hint": "Tipp: Im Handy-Browser über „Zum Home-Bildschirm“ als App installieren.",
      "web.audio_autoplay_hint": "Falls dein Browser Autoplay blockiert, tippe kurz auf Play im Audio-Player.",

      "dialog.window_title": "Einstellungen – Plexster",
      "dialog.header": "EINSTELLUNGEN",
      "dialog.subtitle": "Alles wird ausschließlich lokal in diesem Browser (localStorage) gespeichert.",
      "dialog.section.language": "SPRACHE / LANGUAGE",
      "dialog.language_label": "Sprache",
      "dialog.section.lookup": "ONLINE-JAHRESPRÜFUNG",
      "dialog.order_label": "Reihenfolge",
      "dialog.order.itunes_first": "iTunes → MusicBrainz (Empfohlen)",
      "dialog.order.musicbrainz_first": "MusicBrainz → iTunes",
      "dialog.order_hint": "Der zweite Dienst greift automatisch als Fallback bei Fehlern, Cooldown oder fehlendem Treffer.",

      "dialog.plex_enabled": "Plex Media Server aktivieren",
      "dialog.section.plex": "PLEX-VERBINDUNG",
      "dialog.pin_login_btn": "Mit Plex-Account anmelden (PIN)",
      "dialog.pin_cancel_btn": "Abbrechen",
      "dialog.pin.requesting": "Fordere 4-stelligen Code von plex.tv an …",
      "dialog.pin.instructions": "Öffne https://plex.tv/link und gib diesen Code ein:",
      "dialog.pin.open_link": "plex.tv/link öffnen",
      "dialog.pin.copy_code": "Code kopieren",
      "dialog.pin.copied": "Code '{code}' kopiert – jetzt auf plex.tv/link bestätigen.",
      "dialog.pin.success_loading": "Anmeldung erfolgreich! Lade verfügbare Server …",
      "dialog.pin.error_no_code": "Konnte keinen PIN von plex.tv abrufen.",
      "dialog.pin.error_expired": "PIN abgelaufen. Bitte erneut versuchen.",
      "dialog.pin.error_incomplete": "Anmeldung wurde nicht abgeschlossen.",
      "dialog.pin.error_generic": "PIN-Login fehlgeschlagen: {error}",

      "dialog.server_label": "Plex-Server",
      "dialog.server_manual": "Manuelle Server-URL verwenden",
      "dialog.load_servers_btn": "Server laden",
      "dialog.sign_out_btn": "Abmelden / Token löschen",
      "dialog.servers_loading": "Lade Account-Server …",
      "dialog.servers_found": "{count} Server gefunden",
      "dialog.servers_none": "Keine Server im Account",
      "dialog.servers_error_msg": "Server konnten nicht geladen werden: {error}",

      "dialog.manual_header": "MANUELLE EINGABE (ALTERNATIVE)",
      "dialog.url_label": "Server-URL (HTTPS empfohlen)",
      "dialog.url_placeholder": "https://xxxx.plex.direct:32400",
      "dialog.token_label": "Plex-Token",
      "dialog.token_placeholder": "X-Plex-Token eingeben",
      "dialog.token_saved_placeholder": "Gespeichert (leer lassen zum Beibehalten)",
      "dialog.token_show": "Anzeigen",
      "dialog.token_hide": "Verbergen",

      "dialog.test_btn": "Verbindung testen",
      "dialog.test_btn_busy": "Teste …",
      "dialog.test_idle": "Noch nicht getestet",
      "dialog.test_connecting": "Verbinde …",
      "dialog.test_ok": "OK: {name}{suffix}",
      "dialog.test_ok_account": " (Account)",
      "dialog.test_error": "Fehler: {error}",
      "dialog.test_missing_token": "Token fehlt oder PIN nutzen",
      "dialog.test_missing_target": "Server oder URL angeben",

      "dialog.help_toggle": "{prefix} Hinweise für Browser & Plex (HTTPS / Mixed Content)",
      "dialog.help_html":
        "<div style='color:#D1D5DB; font-size:12px; line-height:1.5;'>" +
        "<b>1. Plex-Login per PIN (Empfohlen):</b><br>" +
        "Einfach über <b>plex.tv/link</b> anmelden. Dein Token bleibt ausschließlich lokal in diesem Browser.<br><br>" +
        "<b>2. HTTPS-Hinweis im Browser (Mixed Content):</b><br>" +
        "Eine <b>https://</b>-Website (wie GitHub Pages) darf aus Sicherheitsgründen nicht auf unverschlüsselte lokale Adressen wie <code>http://192.168.x.x:32400</code> zugreifen. " +
        "Über die automatischen verschlüsselten <b>*.plex.direct</b>-Verbindungen aus dem PIN-Login (oder eine eigene HTTPS-URL) klappt es direkt.<br><br>" +
        "<b>3. Alternative für unverschlüsseltes Heimnetz / Sonos:</b><br>" +
        "Nutze dafür die selbst gehostete Proxmox-LXC-/Docker-Version oder die Windows-EXE." +
        "</div>",
      "dialog.storage_hint": "Token, Sprache und Optionen liegen ausschließlich in deinem Browser (localStorage).",
      "dialog.cancel_btn": "Abbrechen",
      "dialog.save_btn": "Speichern",

      "game.round": "Runde {count}",
      "game.buffer": "Puffer: {count}/{total}",
      "game.player_info": "Ausgabe: Dieser Browser  •  Quelle: {source}",
      "game.status.scanning": "Scanne Musikquelle...",
      "game.status.no_songs": "Keine Songs in dieser Quelle gefunden!",
      "game.status.buffering": "Lade erste Songs in den Puffer...",
      "game.status.ready": "Bereit für den ersten Song!",
      "game.status.waiting": "Warte auf Songs im Puffer...",
      "game.status.playing": "♪ Läuft in diesem Browser...",
      "game.status.paused": "⏸ Pausiert",
      "game.status.reveal": "Auflösung",
      "game.status.load_error": "Fehler beim Laden – siehe Aktivitätsprotokoll",

      "game.btn.next": "Nächster Song",
      "game.btn.pause": "Pause",
      "game.btn.resume": "Fortsetzen",
      "game.btn.reveal": "Auflösen",
      "game.btn.back": "← Beenden & Einstellungen",

      "game.card.idle": "Starte den ersten Song, sobald der Puffer bereit ist.",
      "game.card.mystery_title": "Song läuft – rate Interpret, Titel & Jahr!",
      "game.card.mystery_hint": "Klicke auf „Auflösen“, um die Lösung zu zeigen.",

      "game.reveal.label_band": "Band:",
      "game.reveal.label_album": "Album:",
      "game.reveal.label_track": "Track:",
      "game.reveal.source_mb_diff": "Jahr über MusicBrainz  •  Tag: {tag_year}",
      "game.reveal.source_mb": "Jahr über MusicBrainz",
      "game.reveal.source_itunes_diff": "Jahr über iTunes  •  Tag: {tag_year}",
      "game.reveal.source_itunes": "Jahr über iTunes",
      "game.reveal.source_tag": "Jahr aus Metadaten",
      "game.reveal.source_unknown": "Kein Erscheinungsjahr in den Metadaten",
      "game.reveal.sampler_itunes": "  •  Sampler-Infos über iTunes",
      "game.reveal.sampler_mb": "  •  Sampler-Infos über MusicBrainz",

      "log.language_changed": "Sprache geändert auf: {language}.",
      "log.local_selected": "{count} lokale Audiodatei(en) ausgewählt ({name}).",
      "log.no_local_files": "Bitte zuerst einen Musik-Ordner oder Audiodateien wählen.",
      "log.no_supported_files": "Keine unterstützten Audiodateien (MP3, FLAC, M4A, OGG, WAV) gefunden.",
      "log.invalid_plex_selection": "Bitte zuerst mit Plex verbinden und eine Musik-Mediathek wählen.",
      "log.plex_disabled": "Plex Media Server wurde deaktiviert (nur lokaler Modus).",
      "log.plex_enabled": "Plex Media Server wurde aktiviert.",
      "log.plex_creds_missing": "Bitte per Plex-PIN anmelden oder Server-URL und Token eintragen.",
      "log.plex_connecting": "Verbinde mit Plex-Server...",
      "log.plex_connected": "Verbunden mit '{name}' ({hint}).",
      "log.plex_connected_account": "Account",
      "log.plex_connect_error": "Verbindungsfehler: {error}",
      "log.plex_signed_out": "Plex-Token wurde aus diesem Browser gelöscht.",
      "log.libraries_found": "{count} Musik-Mediathek(en) gefunden.",
      "log.libraries_error": "Fehler beim Laden der Mediatheken: {error}",
      "log.scanning": "Scanne '{title}'...",
      "log.no_songs": "Keine Songs in '{title}' gefunden.",
      "log.songs_ready": "{count} Songs bereit.",
      "log.online_check_active": "Online-Jahresprüfung ({order}) ist aktiv.",
      "log.order_itunes_first": "iTunes → MusicBrainz",
      "log.order_musicbrainz_first": "MusicBrainz → iTunes",
      "log.quiz_stopped": "Quiz beendet.",
      "log.quiz_start_error": "Fehler beim Starten: {error}",
      "log.preload_error": "Puffer-Fehler: {error}",

      "log.mb_paused": "MusicBrainz pausiert (noch ~{seconds}s) – prüfe Fallback.",
      "log.mb_retry": "MusicBrainz HTTP {status} – 1 Wiederholung in {delay}s …",
      "log.mb_cooldown": "MusicBrainz weiterhin HTTP {status} – Cooldown ({cooldown}s), prüfe Fallback.",
      "log.mb_http": "MusicBrainz Hinweis: HTTP {status} – prüfe Fallback.",
      "log.mb_unreachable": "MusicBrainz nicht erreichbar – prüfe Fallback.",
      "log.itunes_paused": "iTunes pausiert (noch ~{seconds}s) – nutze Tag-Daten.",
      "log.itunes_limit": "iTunes-Limit erreicht (20/Min.) – nutze Tag-Daten.",
      "log.itunes_unreachable": "iTunes nicht erreichbar – prüfe Fallback.",

      "enrich.generic_skipped": "Online-Prüfung übersprungen (generische Metadaten: '{label}').",
      "enrich.note_year_diff": "Jahr {year} (Tag: {tag_year})",
      "enrich.note_year": "Jahr {year}",
      "enrich.note_artist": "Band: {artist}",
      "enrich.note_album": "Album: {album}",
      "enrich.prefix_itunes": "iTunes",
      "enrich.prefix_itunes_fb": "iTunes-Fallback",
      "enrich.prefix_mb": "MusicBrainz",
      "enrich.prefix_mb_fb": "MusicBrainz-Fallback",

      "error.plex_mixed_content": "Browser blockiert unverschlüsseltes http:// auf einer https://-Seite. Nutze PIN-Login (*.plex.direct) oder eine HTTPS-URL.",
      "error.plex_no_reachable": "Keine erreichbare Plex-Verbindung gefunden (HTTPS/CORS prüfen).",
      "error.plex_creds_needed": "Bitte per Plex-PIN anmelden oder URL und Token angeben.",
    },

    en: {
      "app.window_title": "Plexster – Browser Music Quiz",
      "app.subtitle": "Client-side music quiz for local folders & Plex",
      "app.subtitle_local": "Local browser music quiz",
      "app.privacy_badge": "100% local in your browser – no music files or credentials are ever uploaded.",
      "common.unknown": "Unknown",
      "common.unknown_year": "unknown",
      "common.loading_badge": "Loading …",

      "server.owned": "{name} (Own server)",
      "server.shared_by": "{name} (Shared by {owner})",
      "server.shared": "{name} (Shared)",
      "server.saved": "{name} (Saved)",

      "settings.open_btn": "Settings",
      "settings.status.idle": "Not connected",
      "settings.status.connecting": "Connecting …",
      "settings.status.connected_server": "Connected: {name}",
      "settings.status.folder": "Selected: {count} songs",
      "settings.status.no_folder": "No music selected",
      "settings.status.connection_failed": "Connection failed",

      "settings.section.source": "1  •  SOURCE",
      "settings.tab.local": "Local Folder",
      "settings.tab.plex": "Plex Server",
      "settings.tab.plex_disabled_tip": "Plex is disabled – click to open settings",

      "settings.local.folder_label": "Music from your device",
      "settings.local.choose_folder_btn": "Choose folder…",
      "settings.local.choose_files_btn": "Pick audio files…",
      "settings.local.none_selected": "No folder or audio files selected yet.",
      "settings.local.selected_summary": "{name}  •  {count} supported audio file(s)",
      "settings.local.hint": "Supports MP3, FLAC, M4A, OGG, and WAV. Everything stays local on your device – zero uploads!",

      "settings.plex.summary_connected": "Connected to {name}  ({mode})",
      "settings.plex.summary_account_mode": "Plex Account",
      "settings.plex.summary_account": "Account server: {name}",
      "settings.plex.summary_url": "Server: {url}",
      "settings.plex.summary_missing": "Configure Plex PIN login or credentials in Settings.",
      "settings.connect.idle": "Connect",
      "settings.connect.connecting": "Connecting …",
      "settings.connect.connected": "Connected",
      "settings.connect.error": "Check settings",

      "settings.section.quiz": "2  •  QUIZ CONFIGURATION",
      "settings.refresh_btn": "Refresh lists",
      "settings.refresh_btn_loading": "Loading …",
      "settings.library_label": "Music Library",
      "settings.library_placeholder_idle": "Connect to server first...",
      "settings.library_placeholder_loading": "Loading libraries …",
      "settings.library_placeholder_empty": "No library loaded",
      "settings.queue_size_label": "Buffer size",
      "settings.online_check": "Verify original year online (iTunes / MusicBrainz)",
      "settings.online_check_tip": "Asynchronously checks the earliest release year online while buffering (default: iTunes → MusicBrainz).",

      "settings.section.log": "ACTIVITY LOG",
      "settings.clear_log": "Clear",
      "settings.start_btn": "START QUIZ",
      "web.pwa_hint": "Tip: Use 'Add to Home Screen' in your mobile browser to install as an app.",
      "web.audio_autoplay_hint": "If your browser blocks autoplay, tap Play in the audio player.",

      "dialog.window_title": "Settings – Plexster",
      "dialog.header": "SETTINGS",
      "dialog.subtitle": "All settings are stored strictly locally in this browser (localStorage).",
      "dialog.section.language": "SPRACHE / LANGUAGE",
      "dialog.language_label": "Language",
      "dialog.section.lookup": "ONLINE YEAR LOOKUP",
      "dialog.order_label": "Order",
      "dialog.order.itunes_first": "iTunes → MusicBrainz (Recommended)",
      "dialog.order.musicbrainz_first": "MusicBrainz → iTunes",
      "dialog.order_hint": "The second service is automatically used as a fallback on errors, cooldown, or no match.",

      "dialog.plex_enabled": "Enable Plex Media Server",
      "dialog.section.plex": "PLEX CONNECTION",
      "dialog.pin_login_btn": "Sign in with Plex Account (PIN)",
      "dialog.pin_cancel_btn": "Cancel",
      "dialog.pin.requesting": "Requesting 4-character PIN from plex.tv …",
      "dialog.pin.instructions": "Open https://plex.tv/link and enter this code:",
      "dialog.pin.open_link": "Open plex.tv/link",
      "dialog.pin.copy_code": "Copy code",
      "dialog.pin.copied": "Code '{code}' copied – now confirm at plex.tv/link.",
      "dialog.pin.success_loading": "Signed in! Loading available servers …",
      "dialog.pin.error_no_code": "Could not retrieve a PIN from plex.tv.",
      "dialog.pin.error_expired": "PIN expired. Please try again.",
      "dialog.pin.error_incomplete": "Sign-in was not completed.",
      "dialog.pin.error_generic": "PIN login failed: {error}",

      "dialog.server_label": "Plex Server",
      "dialog.server_manual": "Use manual server URL",
      "dialog.load_servers_btn": "Load servers",
      "dialog.sign_out_btn": "Sign out / Clear token",
      "dialog.servers_loading": "Loading account servers …",
      "dialog.servers_found": "{count} server(s) found",
      "dialog.servers_none": "No servers in account",
      "dialog.servers_error_msg": "Could not load servers: {error}",

      "dialog.manual_header": "MANUAL INPUT (ALTERNATIVE)",
      "dialog.url_label": "Server URL (HTTPS recommended)",
      "dialog.url_placeholder": "https://xxxx.plex.direct:32400",
      "dialog.token_label": "Plex Token",
      "dialog.token_placeholder": "Enter X-Plex-Token",
      "dialog.token_saved_placeholder": "Saved (leave blank to keep)",
      "dialog.token_show": "Show",
      "dialog.token_hide": "Hide",

      "dialog.test_btn": "Test connection",
      "dialog.test_btn_busy": "Testing …",
      "dialog.test_idle": "Not tested yet",
      "dialog.test_connecting": "Connecting …",
      "dialog.test_ok": "OK: {name}{suffix}",
      "dialog.test_ok_account": " (Account)",
      "dialog.test_error": "Error: {error}",
      "dialog.test_missing_token": "Missing token or use PIN",
      "dialog.test_missing_target": "Choose server or URL",

      "dialog.help_toggle": "{prefix} Browser & Plex notes (HTTPS / Mixed Content)",
      "dialog.help_html":
        "<div style='color:#D1D5DB; font-size:12px; line-height:1.5;'>" +
        "<b>1. Plex PIN Login (Recommended):</b><br>" +
        "Simply sign in via <b>plex.tv/link</b>. Your token stays strictly local inside this browser.<br><br>" +
        "<b>2. Browser HTTPS note (Mixed Content):</b><br>" +
        "An <b>https://</b> website (like GitHub Pages) cannot connect to unencrypted local URLs such as <code>http://192.168.x.x:32400</code>. " +
        "Encrypted <b>*.plex.direct</b> addresses from PIN login (or your own HTTPS URL) usually work directly.<br><br>" +
        "<b>3. Alternative for local HTTP / Sonos:</b><br>" +
        "Use the self-hosted Proxmox LXC / Docker edition or the Windows EXE." +
        "</div>",
      "dialog.storage_hint": "Token, language, and options are stored in your browser (localStorage) only.",
      "dialog.cancel_btn": "Cancel",
      "dialog.save_btn": "Save",

      "game.round": "Round {count}",
      "game.buffer": "Buffer: {count}/{total}",
      "game.player_info": "Output: This Browser  •  Source: {source}",
      "game.status.scanning": "Scanning music source...",
      "game.status.no_songs": "No songs found in this source!",
      "game.status.buffering": "Loading first songs into buffer...",
      "game.status.ready": "Ready for the first song!",
      "game.status.waiting": "Waiting for songs in buffer...",
      "game.status.playing": "♪ Playing in this browser...",
      "game.status.paused": "⏸ Paused",
      "game.status.reveal": "Reveal",
      "game.status.load_error": "Loading error – see activity log",

      "game.btn.next": "Next Song",
      "game.btn.pause": "Pause",
      "game.btn.resume": "Resume",
      "game.btn.reveal": "Reveal",
      "game.btn.back": "← Exit & Settings",

      "game.card.idle": "Start the first song once the buffer is ready.",
      "game.card.mystery_title": "Song is playing – guess artist, title & year!",
      "game.card.mystery_hint": "Click \"Reveal\" to show the answer.",

      "game.reveal.label_band": "Band:",
      "game.reveal.label_album": "Album:",
      "game.reveal.label_track": "Track:",
      "game.reveal.source_mb_diff": "Year via MusicBrainz  •  Tag: {tag_year}",
      "game.reveal.source_mb": "Year via MusicBrainz",
      "game.reveal.source_itunes_diff": "Year via iTunes  •  Tag: {tag_year}",
      "game.reveal.source_itunes": "Year via iTunes",
      "game.reveal.source_tag": "Year from metadata",
      "game.reveal.source_unknown": "No release year in metadata",
      "game.reveal.sampler_itunes": "  •  Sampler info via iTunes",
      "game.reveal.sampler_mb": "  •  Sampler info via MusicBrainz",

      "log.language_changed": "Language changed to: {language}.",
      "log.local_selected": "Selected {count} local audio file(s) ({name}).",
      "log.no_local_files": "Please select a music folder or audio files first.",
      "log.no_supported_files": "No supported audio files (MP3, FLAC, M4A, OGG, WAV) found.",
      "log.invalid_plex_selection": "Please connect to Plex and choose a music library first.",
      "log.plex_disabled": "Plex Media Server was disabled (local mode only).",
      "log.plex_enabled": "Plex Media Server was enabled.",
      "log.plex_creds_missing": "Please sign in with Plex PIN or enter a Server URL and Token.",
      "log.plex_connecting": "Connecting to Plex server...",
      "log.plex_connected": "Connected to '{name}' ({hint}).",
      "log.plex_connected_account": "Account",
      "log.plex_connect_error": "Connection error: {error}",
      "log.plex_signed_out": "Plex token removed from this browser.",
      "log.libraries_found": "{count} music library(ies) found.",
      "log.libraries_error": "Failed to load libraries: {error}",
      "log.scanning": "Scanning '{title}'...",
      "log.no_songs": "No songs found in '{title}'.",
      "log.songs_ready": "{count} songs ready.",
      "log.online_check_active": "Online original-year check ({order}) is enabled.",
      "log.order_itunes_first": "iTunes → MusicBrainz",
      "log.order_musicbrainz_first": "MusicBrainz → iTunes",
      "log.quiz_stopped": "Quiz stopped.",
      "log.quiz_start_error": "Failed to start quiz: {error}",
      "log.preload_error": "Preload error: {error}",

      "log.mb_paused": "MusicBrainz paused (~{seconds}s left) – trying fallback.",
      "log.mb_retry": "MusicBrainz HTTP {status} – 1 retry in {delay}s …",
      "log.mb_cooldown": "MusicBrainz still HTTP {status} – cooldown ({cooldown}s), trying fallback.",
      "log.mb_http": "MusicBrainz notice: HTTP {status} – trying fallback.",
      "log.mb_unreachable": "MusicBrainz unreachable – trying fallback.",
      "log.itunes_paused": "iTunes paused (~{seconds}s left) – using metadata.",
      "log.itunes_limit": "iTunes limit reached (20/min) – using metadata.",
      "log.itunes_unreachable": "iTunes unreachable – trying fallback.",

      "enrich.generic_skipped": "Online check skipped (generic metadata: '{label}').",
      "enrich.note_year_diff": "Year {year} (tag: {tag_year})",
      "enrich.note_year": "Year {year}",
      "enrich.note_artist": "Band: {artist}",
      "enrich.note_album": "Album: {album}",
      "enrich.prefix_itunes": "iTunes",
      "enrich.prefix_itunes_fb": "iTunes fallback",
      "enrich.prefix_mb": "MusicBrainz",
      "enrich.prefix_mb_fb": "MusicBrainz fallback",

      "error.plex_mixed_content": "Browser blocked unencrypted http:// on an https:// page. Use PIN login (*.plex.direct) or an HTTPS URL.",
      "error.plex_no_reachable": "No reachable Plex connection found (check HTTPS / CORS).",
      "error.plex_creds_needed": "Please sign in with Plex PIN or enter a URL and Token.",
    },
  };

  function detectLanguage() {
    try {
      const saved = (localStorage.getItem(STORAGE_KEY) || "").trim().toLowerCase();
      if (saved === "de" || saved === "en") return saved;
    } catch (_) {}
    const nav = (navigator.language || "").toLowerCase();
    return nav.startsWith("de") ? "de" : "en";
  }

  let currentLang = detectLanguage();

  function setLanguage(lang, persist = true) {
    const normalized = lang === "de" ? "de" : "en";
    currentLang = normalized;
    if (persist) {
      try {
        localStorage.setItem(STORAGE_KEY, normalized);
      } catch (_) {}
    }
    return currentLang;
  }

  function getLanguage() {
    return currentLang;
  }

  function t(key, vars = {}) {
    const cat = CATALOGS[currentLang] || CATALOGS.en;
    let text = Object.prototype.hasOwnProperty.call(cat, key)
      ? String(cat[key])
      : Object.prototype.hasOwnProperty.call(CATALOGS.en, key)
        ? String(CATALOGS.en[key])
        : key;
    for (const [k, v] of Object.entries(vars)) {
      text = text.replaceAll(`{${k}}`, String(v));
    }
    return text;
  }

  window.PlexsterI18n = { CATALOGS, getLanguage, setLanguage, t };
})();
