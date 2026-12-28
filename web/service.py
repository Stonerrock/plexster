import collections
import os
import secrets
import threading
import time
from datetime import datetime
from typing import Any, Deque, Dict, List, Optional, Tuple

from core.config import AppConfig, clamp_queue_size, load_config, save_config
from core.i18n import SUPPORTED_LANGUAGES, _CATALOGS, get_language, set_language, t
from core.models import MusicLibrary, PlayerDevice, PlexServerInfo, TrackInfo
from core.quiz_engine import QuizCallbacks, QuizEngine
from providers.local_provider import SUPPORTED_EXTENSIONS, LocalFolderProvider
from providers.plex_provider import PlexProvider


BROWSER_DEVICE = PlayerDevice(
    id="browser",
    name="Browser",
    device_type="Lokal",
    is_local_pc=True,
)


def _now_hhmmss() -> str:
    return datetime.now().strftime("%H:%M:%S")


def _format_year_source(track: TrackInfo) -> str:
    if track.year_source == "musicbrainz":
        if track.tag_year is not None and track.original_year != track.tag_year:
            source_text = t("game.reveal.source_mb_diff", tag_year=track.tag_year)
        else:
            source_text = t("game.reveal.source_mb")
    elif track.year_source == "itunes":
        if track.tag_year is not None and track.original_year != track.tag_year:
            source_text = t("game.reveal.source_itunes_diff", tag_year=track.tag_year)
        else:
            source_text = t("game.reveal.source_itunes")
    elif track.tag_year is not None:
        source_text = t("game.reveal.source_tag")
    else:
        source_text = t("game.reveal.source_unknown")

    if track.metadata_source == "itunes":
        source_text += t("game.reveal.sampler_itunes")
    elif track.metadata_source == "musicbrainz" or track.metadata_from_musicbrainz:
        source_text += t("game.reveal.sampler_mb")
    return source_text


def _get_music_root() -> Optional[str]:
    raw = os.environ.get("PLEXSTER_MUSIC_ROOT", "").strip()
    if not raw:
        return None
    if os.path.isdir(raw):
        return os.path.realpath(raw)
    return None


def _is_within_root(candidate: str, root: str) -> bool:
    try:
        return os.path.commonpath([os.path.realpath(candidate), os.path.realpath(root)]) == os.path.realpath(root)
    except ValueError:
        return False


class PlexsterWebService:
    """Thread-safe controller wrapping core/ and providers/ for the FastAPI web UI."""

    def __init__(self, auto_connect: bool = True):
        self._lock = threading.RLock()
        self._config, cfg_error = load_config()
        self._plex_provider = PlexProvider()
        self._local_provider = LocalFolderProvider()
        self._logs: Deque[Dict[str, str]] = collections.deque(maxlen=200)

        self._plex_state = "idle"  # idle | connecting | connected | error
        self._connected_server_name = ""
        self._connected_via_account = False
        self._plex_error = ""
        self._loading_libraries = False
        self._loading_devices = False
        self._libraries: List[MusicLibrary] = []
        self._devices: List[PlayerDevice] = []
        self._account_servers: List[PlexServerInfo] = []

        self._selected_library_id = ""
        self._selected_device_id = BROWSER_DEVICE.id

        self._game_active = False
        self._revealed = False
        self._paused = False
        self._status_key = "game.status.init"
        self._status_text = t("game.status.init")
        self._queue_count = 0
        self._current_track: Optional[TrackInfo] = None
        self._current_track_token = ""
        self._active_source_label = ""
        self._active_device: PlayerDevice = BROWSER_DEVICE
        self._active_device_label = ""
        self._connect_generation = 0

        # PIN login state
        self._pin_lock = threading.Lock()
        self._pin_login = None
        self._pin_cancel_event = threading.Event()
        self._pin_state: Dict[str, Any] = {
            "status": "idle",  # idle | requesting | waiting | success | error
            "pin": "",
            "url": "https://plex.tv/link",
            "message": "",
            "servers": [],
        }

        callbacks = QuizCallbacks(
            on_log=self._append_log,
            on_status=self._set_status_text,
            on_queue_changed=self._on_queue_changed,
            on_song_ready=self._on_song_ready,
        )
        self._engine = QuizEngine(callbacks)

        if cfg_error:
            self._append_log(cfg_error)

        if auto_connect and self._config.plex_enabled and self._has_plex_credentials():
            self.connect_plex()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _has_plex_credentials(self) -> bool:
        return bool(self._config.token and (self._config.plex_server_id or self._config.plex_server_name or self._config.url))

    def _append_log(self, text: str) -> None:
        with self._lock:
            self._logs.append({"time": _now_hhmmss(), "text": str(text)})

    def _set_status_key(self, key: str) -> None:
        with self._lock:
            self._status_key = key
            self._status_text = t(key)

    def _set_status_text(self, text: str) -> None:
        with self._lock:
            self._status_key = ""
            self._status_text = str(text)

    def _on_queue_changed(self, count: int) -> None:
        with self._lock:
            self._queue_count = max(0, int(count))

    def _on_song_ready(self, _track: TrackInfo) -> None:
        with self._lock:
            if self._game_active and self._engine.round_count == 0 and self._current_track is None:
                self._status_key = "game.status.ready"
                self._status_text = t("game.status.ready")

    def _all_devices(self) -> List[PlayerDevice]:
        return [BROWSER_DEVICE, *self._devices]

    def _device_label(self, device: PlayerDevice) -> str:
        if device.id == BROWSER_DEVICE.id:
            return t("device.this_browser")
        return device.label

    def _serialize_servers(self, servers: List[PlexServerInfo]) -> List[Dict[str, Any]]:
        return [
            {
                "id": s.id,
                "name": s.name,
                "owned": s.owned,
                "owner": s.owner,
                "label": s.label,
            }
            for s in servers
        ]

    # ------------------------------------------------------------------
    # State & Settings
    # ------------------------------------------------------------------
    def get_state(self) -> Dict[str, Any]:
        with self._lock:
            lang = get_language()
            catalog = _CATALOGS.get(lang, _CATALOGS["en"])
            effective_source = self._config.source_mode if self._config.plex_enabled else "local"
            active_device_label = (
                self._device_label(self._active_device)
                if self._game_active
                else self._active_device_label
            )
            status_text = t(self._status_key) if self._status_key else self._status_text
            is_browser = self._active_device.id == BROWSER_DEVICE.id

            reveal_data = None
            if self._revealed and self._current_track is not None:
                tr = self._current_track
                reveal_data = {
                    "year": str(tr.display_year) if tr.display_year is not None else "—",
                    "year_source_text": _format_year_source(tr),
                    "band": tr.display_artist,
                    "album": tr.display_album or "—",
                    "track": tr.title or t("common.unknown"),
                }

            audio_url = None
            if self._game_active and is_browser and self._current_track is not None and self._current_track_token:
                audio_url = f"/api/audio/{self._current_track_token}"

            return {
                "lang": lang,
                "strings": catalog,
                "config": {
                    "url": self._config.url,
                    "has_token": bool(self._config.token),
                    "queue_size": self._config.queue_size,
                    "source_mode": effective_source,
                    "local_folder": self._config.local_folder,
                    "musicbrainz_enabled": self._config.musicbrainz_enabled,
                    "plex_enabled": self._config.plex_enabled,
                    "plex_server_id": self._config.plex_server_id,
                    "plex_server_name": self._config.plex_server_name,
                    "year_lookup_order": self._config.year_lookup_order,
                    "language": self._config.language,
                },
                "plex": {
                    "state": self._plex_state,
                    "server_name": self._connected_server_name,
                    "via_account": self._connected_via_account,
                    "error": self._plex_error,
                    "loading_libraries": self._loading_libraries,
                    "loading_devices": self._loading_devices,
                    "servers": self._serialize_servers(self._account_servers),
                },
                "libraries": [{"id": lib.id, "title": lib.title} for lib in self._libraries],
                "devices": [
                    {
                        "id": dev.id,
                        "name": dev.name,
                        "device_type": dev.device_type,
                        "is_browser": dev.id == BROWSER_DEVICE.id,
                        "label": self._device_label(dev),
                    }
                    for dev in self._all_devices()
                ],
                "selected_library_id": self._selected_library_id,
                "selected_device_id": self._selected_device_id,
                "game": {
                    "active": self._game_active,
                    "revealed": self._revealed,
                    "paused": self._paused,
                    "round": self._engine.round_count,
                    "queue_count": self._queue_count,
                    "queue_size": self._engine.queue_size if self._game_active else self._config.queue_size,
                    "status": status_text,
                    "active_source": self._active_source_label,
                    "active_device": active_device_label,
                    "is_browser_playback": is_browser,
                    "has_track": self._current_track is not None,
                    "audio_url": audio_url,
                    "reveal": reveal_data,
                },
                "logs": list(self._logs),
            }

    def update_settings(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        should_reconnect = False
        should_disconnect = False

        with self._lock:
            old_plex_enabled = self._config.plex_enabled
            old_url = self._config.url
            old_token = self._config.token
            old_server_id = self._config.plex_server_id
            old_server_name = self._config.plex_server_name

            if "language" in payload:
                req_lang = str(payload.get("language", "")).strip().lower()
                if req_lang in SUPPORTED_LANGUAGES and req_lang != self._config.language:
                    self._config.language = set_language(req_lang)
                    lang_name = t("dialog.language_de") if req_lang == "de" else t("dialog.language_en")
                    self._append_log(t("log.language_changed", language=lang_name))

            if "plex_enabled" in payload:
                self._config.plex_enabled = bool(payload["plex_enabled"])
                if not self._config.plex_enabled:
                    self._config.source_mode = "local"
                    if old_plex_enabled:
                        self._append_log(t("log.plex_disabled"))
                        should_disconnect = True
                elif not old_plex_enabled:
                    self._append_log(t("log.plex_enabled"))

            if "source_mode" in payload:
                sm = str(payload["source_mode"]).strip().lower()
                if sm in ("plex", "local"):
                    if sm == "plex" and not self._config.plex_enabled:
                        self._config.source_mode = "local"
                    else:
                        self._config.source_mode = sm

            if "local_folder" in payload:
                new_folder = str(payload.get("local_folder", "")).strip()
                music_root = _get_music_root()
                if new_folder and music_root and not _is_within_root(new_folder, music_root):
                    raise ValueError("Folder path is outside PLEXSTER_MUSIC_ROOT.")
                if new_folder != self._config.local_folder:
                    self._config.local_folder = new_folder
                    if new_folder:
                        self._append_log(t("log.local_folder_selected", folder=new_folder))

            if "queue_size" in payload:
                self._config.queue_size = clamp_queue_size(payload["queue_size"])

            if "musicbrainz_enabled" in payload:
                new_mb = bool(payload["musicbrainz_enabled"])
                if new_mb != self._config.musicbrainz_enabled:
                    self._config.musicbrainz_enabled = new_mb
                    order_label = (
                        t("log.order_itunes_first")
                        if self._config.year_lookup_order == "itunes_first"
                        else t("log.order_musicbrainz_first")
                    )
                    state_txt = t("log.state_enabled") if new_mb else t("log.state_disabled")
                    self._append_log(t("log.online_check_toggled", order=order_label, state=state_txt))

            if "year_lookup_order" in payload:
                order = str(payload.get("year_lookup_order", "")).strip().lower()
                if order in ("itunes_first", "musicbrainz_first"):
                    self._config.year_lookup_order = order

            if "url" in payload:
                self._config.url = str(payload.get("url", "")).strip()

            if payload.get("clear_token"):
                self._config.token = ""
            elif "token" in payload:
                new_token = str(payload.get("token", "")).strip()
                if new_token:
                    self._config.token = new_token

            if "plex_server_id" in payload:
                self._config.plex_server_id = str(payload.get("plex_server_id", "")).strip()
            if "plex_server_name" in payload:
                self._config.plex_server_name = str(payload.get("plex_server_name", "")).strip()

            save_err = save_config(self._config)
            if save_err:
                self._append_log(save_err)

            creds_changed = (
                old_url != self._config.url
                or old_token != self._config.token
                or old_server_id != self._config.plex_server_id
                or old_server_name != self._config.plex_server_name
                or (not old_plex_enabled and self._config.plex_enabled)
            )
            if should_disconnect:
                self._disconnect_plex_locked()
            elif creds_changed and self._config.plex_enabled and self._has_plex_credentials():
                should_reconnect = True

        if should_reconnect:
            self.connect_plex()

        return self.get_state()

    # ------------------------------------------------------------------
    # Plex connection, libraries & clients
    # ------------------------------------------------------------------
    def _disconnect_plex_locked(self) -> None:
        self._connect_generation += 1
        self._plex_provider.disconnect()
        self._plex_state = "idle"
        self._connected_server_name = ""
        self._connected_via_account = False
        self._plex_error = ""
        self._loading_libraries = False
        self._loading_devices = False
        self._libraries = []
        self._devices = []
        self._selected_library_id = ""
        self._selected_device_id = BROWSER_DEVICE.id

    def connect_plex(self) -> Dict[str, Any]:
        with self._lock:
            if not self._config.plex_enabled:
                self._disconnect_plex_locked()
                return self.get_state()
            if not self._has_plex_credentials():
                self._plex_state = "error"
                self._plex_error = t("log.plex_creds_missing")
                self._append_log(self._plex_error)
                return self.get_state()

            self._connect_generation += 1
            gen = self._connect_generation
            self._plex_state = "connecting"
            self._plex_error = ""
            self._loading_libraries = True
            self._loading_devices = True
            token = self._config.token
            server_id = self._config.plex_server_id
            server_name = self._config.plex_server_name
            url = self._config.url
            self._append_log(t("log.plex_connecting"))

        def _worker() -> None:
            try:
                name, resolved_url = self._plex_provider.connect_to_server(
                    token=token,
                    server_id=server_id,
                    server_name=server_name,
                    fallback_url=url,
                )
                via_account = bool(server_id or server_name)
                with self._lock:
                    if gen != self._connect_generation:
                        return
                    self._plex_state = "connected"
                    self._connected_server_name = name
                    self._connected_via_account = via_account
                    self._plex_error = ""
                    hint = t("log.plex_connected_account") if via_account else (resolved_url or url)
                    self._append_log(t("log.plex_connected", name=name, hint=hint))
                self._fetch_libraries_and_devices(gen, token)
            except Exception as exc:
                with self._lock:
                    if gen != self._connect_generation:
                        return
                    self._plex_state = "error"
                    self._connected_server_name = ""
                    self._connected_via_account = False
                    self._plex_error = str(exc)
                    self._loading_libraries = False
                    self._loading_devices = False
                    self._libraries = []
                    self._devices = []
                    self._append_log(t("log.plex_connect_error", error=exc))

        threading.Thread(target=_worker, daemon=True).start()
        return self.get_state()

    def refresh_plex(self) -> Dict[str, Any]:
        with self._lock:
            if not self._config.plex_enabled:
                return self.get_state()
            if self._plex_state != "connected" or self._plex_provider.plex is None:
                return self.connect_plex()
            gen = self._connect_generation
            token = self._config.token
            self._loading_libraries = True
            self._loading_devices = True

        threading.Thread(
            target=self._fetch_libraries_and_devices,
            args=(gen, token),
            daemon=True,
        ).start()
        return self.get_state()

    def _fetch_libraries_and_devices(self, gen: int, token: str) -> None:
        def _load_libs() -> None:
            self._append_log(t("log.searching_libraries"))
            try:
                libs = self._plex_provider.get_music_libraries()
                with self._lock:
                    if gen != self._connect_generation:
                        return
                    self._libraries = libs
                    self._loading_libraries = False
                    if libs and not any(l.id == self._selected_library_id for l in libs):
                        self._selected_library_id = libs[0].id
                    self._append_log(t("log.libraries_found", count=len(libs)))
            except Exception as exc:
                with self._lock:
                    if gen != self._connect_generation:
                        return
                    self._libraries = []
                    self._loading_libraries = False
                    self._append_log(t("log.libraries_error", error=exc))

        def _load_devs() -> None:
            self._append_log(t("log.searching_clients"))
            try:
                devs = self._plex_provider.get_clients(token, log_cb=self._append_log)
                with self._lock:
                    if gen != self._connect_generation:
                        return
                    self._devices = devs
                    self._loading_devices = False
                    all_ids = {d.id for d in self._all_devices()}
                    if self._selected_device_id not in all_ids:
                        self._selected_device_id = BROWSER_DEVICE.id
                    self._append_log(t("log.clients_found", count=len(devs)))
            except Exception as exc:
                with self._lock:
                    if gen != self._connect_generation:
                        return
                    self._devices = []
                    self._loading_devices = False
                    self._append_log(t("log.clients_error", error=exc))

        threading.Thread(target=_load_libs, daemon=True).start()
        threading.Thread(target=_load_devs, daemon=True).start()

    def test_plex_connection(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            token = str(payload.get("token", "")).strip() or self._config.token
            url = str(payload.get("url", "")).strip() or self._config.url
            server_id = str(payload.get("plex_server_id", "")).strip()
            server_name = str(payload.get("plex_server_name", "")).strip()
            use_manual = bool(payload.get("use_manual", False))

        if not token:
            return {"ok": False, "message": t("dialog.test_missing_token")}
        if use_manual:
            server_id = ""
            server_name = ""
        if not (server_id or server_name or url):
            return {"ok": False, "message": t("dialog.test_missing_target")}

        temp_provider = PlexProvider()
        try:
            name, _resolved = temp_provider.connect_to_server(
                token=token,
                server_id=server_id,
                server_name=server_name,
                fallback_url=url,
            )
            suffix = t("dialog.test_ok_account") if (server_id or server_name) else ""
            return {"ok": True, "server_name": name, "message": t("dialog.test_ok", name=name, suffix=suffix)}
        except Exception as exc:
            return {"ok": False, "message": t("dialog.test_error", error=exc)}

    def list_plex_servers(self, token_override: str = "") -> Dict[str, Any]:
        with self._lock:
            token = token_override.strip() or self._config.token
        if not token:
            return {"ok": False, "message": t("dialog.test_missing_token"), "servers": []}
        try:
            servers = PlexProvider.list_account_servers(token)
            with self._lock:
                self._account_servers = servers
            msg = t("dialog.servers_found", count=len(servers)) if servers else t("dialog.servers_none")
            return {"ok": True, "message": msg, "servers": self._serialize_servers(servers)}
        except Exception as exc:
            return {"ok": False, "message": t("dialog.servers_error_msg", error=exc), "servers": []}

    # ------------------------------------------------------------------
    # Plex PIN Login
    # ------------------------------------------------------------------
    def start_pin_login(self) -> Dict[str, Any]:
        self.cancel_pin_login()
        cancel_event = threading.Event()
        with self._pin_lock:
            self._pin_cancel_event = cancel_event
            self._pin_state = {
                "status": "requesting",
                "pin": "",
                "url": "https://plex.tv/link",
                "message": t("dialog.pin.requesting"),
                "servers": [],
            }

        def _pin_worker() -> None:
            try:
                pin_login = PlexProvider.create_pin_login()
                with self._pin_lock:
                    if cancel_event.is_set():
                        return
                    self._pin_login = pin_login

                pin_login.run(timeout=180)
                pin_code = getattr(pin_login, "pin", "") or ""
                if not pin_code:
                    with self._pin_lock:
                        if not cancel_event.is_set():
                            self._pin_state = {
                                "status": "error",
                                "pin": "",
                                "url": "https://plex.tv/link",
                                "message": t("dialog.pin.error_no_code"),
                                "servers": [],
                            }
                    return

                with self._pin_lock:
                    if cancel_event.is_set():
                        return
                    self._pin_state = {
                        "status": "waiting",
                        "pin": str(pin_code),
                        "url": "https://plex.tv/link",
                        "message": t("dialog.pin.instructions"),
                        "servers": [],
                    }

                deadline = time.monotonic() + 180
                while time.monotonic() < deadline and not cancel_event.is_set():
                    if pin_login.finished:
                        token = getattr(pin_login, "token", "") or ""
                        if token:
                            with self._pin_lock:
                                if cancel_event.is_set():
                                    return
                                self._pin_state["status"] = "success"
                                self._pin_state["message"] = t("dialog.pin.success_loading")
                            with self._lock:
                                self._config.token = token
                                self._config.plex_enabled = True
                                save_err = save_config(self._config)
                                if save_err:
                                    self._append_log(save_err)
                            servers_resp = self.list_plex_servers(token)
                            with self._pin_lock:
                                if not cancel_event.is_set():
                                    self._pin_state["servers"] = servers_resp.get("servers", [])
                                    self._pin_state["message"] = servers_resp.get("message", "")
                            return
                        if getattr(pin_login, "expired", False):
                            with self._pin_lock:
                                if not cancel_event.is_set():
                                    self._pin_state = {
                                        "status": "error",
                                        "pin": "",
                                        "url": "https://plex.tv/link",
                                        "message": t("dialog.pin.error_expired"),
                                        "servers": [],
                                    }
                            return
                        break
                    cancel_event.wait(1.0)

                if not cancel_event.is_set():
                    with self._pin_lock:
                        self._pin_state = {
                            "status": "error",
                            "pin": "",
                            "url": "https://plex.tv/link",
                            "message": t("dialog.pin.error_incomplete"),
                            "servers": [],
                        }
            except Exception as exc:
                if not cancel_event.is_set():
                    with self._pin_lock:
                        self._pin_state = {
                            "status": "error",
                            "pin": "",
                            "url": "https://plex.tv/link",
                            "message": t("dialog.pin.error_generic", error=exc),
                            "servers": [],
                        }
            finally:
                try:
                    pin_obj = getattr(self, "_pin_login", None)
                    if pin_obj is not None:
                        pin_obj.stop()
                except Exception:
                    pass

        threading.Thread(target=_pin_worker, daemon=True).start()
        return self.get_pin_status()

    def get_pin_status(self) -> Dict[str, Any]:
        with self._pin_lock:
            return dict(self._pin_state)

    def cancel_pin_login(self) -> Dict[str, Any]:
        with self._pin_lock:
            self._pin_cancel_event.set()
            pin_obj = self._pin_login
            self._pin_login = None
            self._pin_state = {
                "status": "idle",
                "pin": "",
                "url": "https://plex.tv/link",
                "message": "",
                "servers": [],
            }
        if pin_obj is not None:
            try:
                pin_obj.stop()
            except Exception:
                pass
        return self.get_pin_status()

    # ------------------------------------------------------------------
    # Server-side folder browser (for local folder mode)
    # ------------------------------------------------------------------
    def browse_folder(self, raw_path: str = "") -> Dict[str, Any]:
        music_root = _get_music_root()
        target = (raw_path or "").strip()

        if not target:
            if music_root:
                target = music_root
            elif self._config.local_folder and os.path.isdir(self._config.local_folder):
                target = self._config.local_folder
            elif os.name == "nt":
                target = os.path.expanduser("~")
            else:
                target = "/"

        target = os.path.realpath(target)
        if music_root and not _is_within_root(target, music_root):
            target = music_root

        if not os.path.isdir(target):
            fallback = music_root or (os.path.expanduser("~") if os.name == "nt" else "/")
            target = os.path.realpath(fallback)

        dirs: List[Dict[str, str]] = []
        audio_count = 0
        try:
            with os.scandir(target) as it:
                for entry in it:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            if not entry.name.startswith("."):
                                dirs.append({"name": entry.name, "path": os.path.realpath(entry.path)})
                        elif entry.is_file(follow_symlinks=False):
                            ext = os.path.splitext(entry.name)[1].lower()
                            if ext in SUPPORTED_EXTENSIONS:
                                audio_count += 1
                    except OSError:
                        continue
        except OSError:
            pass

        dirs.sort(key=lambda d: d["name"].lower())

        parent_path: Optional[str] = None
        cand_parent = os.path.dirname(target)
        if cand_parent and os.path.realpath(cand_parent) != target:
            if not music_root or _is_within_root(cand_parent, music_root):
                parent_path = os.path.realpath(cand_parent)

        return {
            "current": target,
            "parent": parent_path,
            "root": music_root,
            "dirs": dirs,
            "audio_count": audio_count,
        }

    # ------------------------------------------------------------------
    # Quiz controls
    # ------------------------------------------------------------------
    def start_quiz(self, payload: Dict[str, Any]) -> Tuple[bool, str, Dict[str, Any]]:
        with self._lock:
            source_mode = str(payload.get("source_mode", self._config.source_mode)).strip().lower()
            if source_mode == "plex" and not self._config.plex_enabled:
                source_mode = "local"
            self._config.source_mode = source_mode if source_mode in ("plex", "local") else "local"

            if "queue_size" in payload:
                self._config.queue_size = clamp_queue_size(payload["queue_size"])
            if "musicbrainz_enabled" in payload:
                self._config.musicbrainz_enabled = bool(payload["musicbrainz_enabled"])
            if "local_folder" in payload and str(payload["local_folder"]).strip():
                candidate_folder = str(payload["local_folder"]).strip()
                music_root = _get_music_root()
                if music_root and not _is_within_root(candidate_folder, music_root):
                    return False, t("log.invalid_local_folder"), self.get_state()
                self._config.local_folder = candidate_folder

            if self._config.source_mode == "local":
                folder = self._config.local_folder
                if not folder or not os.path.isdir(folder):
                    msg = t("log.invalid_local_folder")
                    self._append_log(msg)
                    return False, msg, self.get_state()
                library = MusicLibrary(id=folder, title=os.path.basename(folder) or folder)
                provider = self._local_provider
                device = BROWSER_DEVICE
                self._selected_device_id = BROWSER_DEVICE.id
            else:
                lib_id = str(payload.get("library_id", self._selected_library_id)).strip()
                dev_id = str(payload.get("device_id", self._selected_device_id)).strip() or BROWSER_DEVICE.id
                library = next((l for l in self._libraries if l.id == lib_id), None)
                device = next((d for d in self._all_devices() if d.id == dev_id), None)
                if library is None or device is None:
                    msg = t("log.invalid_plex_selection")
                    self._append_log(msg)
                    return False, msg, self.get_state()
                self._selected_library_id = library.id
                self._selected_device_id = device.id
                provider = self._plex_provider

            save_config(self._config)

            self._game_active = True
            self._revealed = False
            self._paused = False
            self._current_track = None
            self._current_track_token = ""
            self._queue_count = 0
            self._active_source_label = library.title
            self._active_device = device
            self._active_device_label = self._device_label(device)
            self._status_key = "game.status.scanning"
            self._status_text = t("game.status.scanning")

            queue_size = self._config.queue_size
            mb_enabled = self._config.musicbrainz_enabled
            order = self._config.year_lookup_order

        self._engine.start_session(
            provider=provider,
            library=library,
            queue_size=queue_size,
            musicbrainz_enabled=mb_enabled,
            year_lookup_order=order,
        )
        return True, "", self.get_state()

    def next_song(self) -> Dict[str, Any]:
        with self._lock:
            if not self._game_active:
                return self.get_state()
            track = self._engine.next_song()
            if track is None:
                self._status_key = "game.status.waiting"
                self._status_text = t("game.status.waiting")
                return self.get_state()

            self._current_track = track
            self._current_track_token = secrets.token_urlsafe(16)
            self._revealed = False
            self._paused = False
            device = self._active_device

            if device.id == BROWSER_DEVICE.id:
                self._status_key = "game.status.playing_browser"
                self._status_text = t("game.status.playing_browser")
                return self.get_state()

            self._status_key = "game.status.starting"
            self._status_text = t("game.status.starting")

        # External Plex client playback
        try:
            self._plex_provider.play_on_client(device, track)
            with self._lock:
                if self._current_track is track:
                    self._status_key = "game.status.playing"
                    self._status_text = t("game.status.playing")
        except Exception as exc:
            self._append_log(t("log.play_error", error=exc))
            with self._lock:
                self._status_key = "game.status.play_error"
                self._status_text = t("game.status.play_error")

        return self.get_state()

    def toggle_pause(self) -> Dict[str, Any]:
        with self._lock:
            if not self._game_active or self._current_track is None:
                return self.get_state()
            target_paused = not self._paused
            device = self._active_device
            if device.id == BROWSER_DEVICE.id:
                self._paused = target_paused
                self._status_key = "game.status.paused" if target_paused else "game.status.playing_browser"
                self._status_text = t(self._status_key)
                return self.get_state()

        try:
            if target_paused:
                self._plex_provider.pause_on_client(device)
                with self._lock:
                    self._paused = True
                    self._status_key = "game.status.paused"
                    self._status_text = t("game.status.paused")
            else:
                self._plex_provider.resume_on_client(device)
                with self._lock:
                    self._paused = False
                    self._status_key = "game.status.playing"
                    self._status_text = t("game.status.playing")
        except Exception as exc:
            err_key = "log.pause_error" if target_paused else "log.resume_error"
            status_key = "game.status.pause_error" if target_paused else "game.status.resume_error"
            self._append_log(t(err_key, error=exc))
            with self._lock:
                self._status_key = status_key
                self._status_text = t(status_key)

        return self.get_state()

    def reveal(self) -> Dict[str, Any]:
        with self._lock:
            if self._game_active and self._current_track is not None:
                self._revealed = True
                self._status_key = "game.status.reveal"
                self._status_text = t("game.status.reveal")
        return self.get_state()

    def stop_quiz(self) -> Dict[str, Any]:
        self._engine.stop_session()
        with self._lock:
            self._game_active = False
            self._revealed = False
            self._paused = False
            self._current_track = None
            self._current_track_token = ""
            self._queue_count = 0
            self._append_log(t("log.quiz_stopped"))
        return self.get_state()

    def clear_logs(self) -> Dict[str, Any]:
        with self._lock:
            self._logs.clear()
        return self.get_state()

    def get_audio_source(self, token: str) -> Optional[Tuple[str, Optional[str], Optional[str]]]:
        with self._lock:
            if not token or not self._current_track_token:
                return None
            if not secrets.compare_digest(token, self._current_track_token):
                return None
            tr = self._current_track
            if tr is None:
                return None
            return tr.source, tr.file_path, tr.stream_url
