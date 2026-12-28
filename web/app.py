import os
from pathlib import Path
from typing import Any, Dict

import requests
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from core.i18n import SUPPORTED_LANGUAGES, _CATALOGS
from core.version import APP_VERSION
from web.service import PlexsterWebService


STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(title="Plexster Web")
service = PlexsterWebService(auto_connect=os.environ.get("PLEXSTER_NO_AUTOCONNECT", "") != "1")

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(
        STATIC_DIR / "index.html",
        media_type="text/html; charset=utf-8",
        headers={"Cache-Control": "no-cache"},
    )


@app.get("/manifest.webmanifest")
def serve_manifest() -> FileResponse:
    return FileResponse(STATIC_DIR / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/sw.js")
def serve_sw() -> FileResponse:
    return FileResponse(STATIC_DIR / "sw.js", media_type="application/javascript")


@app.get("/icon.svg")
def serve_icon() -> FileResponse:
    return FileResponse(STATIC_DIR / "icon.svg", media_type="image/svg+xml")


@app.get("/api/health")
def api_health() -> Dict[str, str]:
    return {"status": "ok", "version": APP_VERSION}


@app.get("/api/state")
def api_state() -> Dict[str, Any]:
    return service.get_state()


@app.get("/api/i18n/{lang}")
def api_i18n(lang: str) -> Dict[str, Any]:
    code = lang.strip().lower()
    if code not in SUPPORTED_LANGUAGES:
        raise HTTPException(status_code=404, detail="Unsupported language")
    return {"lang": code, "strings": _CATALOGS[code]}


@app.post("/api/settings")
def api_settings(payload: Dict[str, Any]) -> Dict[str, Any]:
    try:
        return service.update_settings(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/plex/connect")
def api_plex_connect() -> Dict[str, Any]:
    return service.connect_plex()


@app.post("/api/plex/refresh")
def api_plex_refresh() -> Dict[str, Any]:
    return service.refresh_plex()


@app.post("/api/plex/test")
def api_plex_test(payload: Dict[str, Any]) -> Dict[str, Any]:
    return service.test_plex_connection(payload)


@app.post("/api/plex/servers")
def api_plex_servers(payload: Dict[str, Any]) -> Dict[str, Any]:
    return service.list_plex_servers(str(payload.get("token", "")))


@app.post("/api/plex/pin/start")
def api_plex_pin_start() -> Dict[str, Any]:
    return service.start_pin_login()


@app.get("/api/plex/pin/status")
def api_plex_pin_status() -> Dict[str, Any]:
    return service.get_pin_status()


@app.post("/api/plex/pin/cancel")
def api_plex_pin_cancel() -> Dict[str, Any]:
    return service.cancel_pin_login()


@app.get("/api/fs/browse")
def api_fs_browse(path: str = Query(default="")) -> Dict[str, Any]:
    return service.browse_folder(path)


@app.post("/api/quiz/start")
def api_quiz_start(payload: Dict[str, Any]) -> JSONResponse:
    ok, message, state = service.start_quiz(payload)
    if not ok:
        return JSONResponse(status_code=400, content={"ok": False, "message": message, "state": state})
    return JSONResponse(content={"ok": True, "state": state})


@app.post("/api/quiz/next")
def api_quiz_next() -> Dict[str, Any]:
    return service.next_song()


@app.post("/api/quiz/pause")
def api_quiz_pause() -> Dict[str, Any]:
    return service.toggle_pause()


@app.post("/api/quiz/reveal")
def api_quiz_reveal() -> Dict[str, Any]:
    return service.reveal()


@app.post("/api/quiz/stop")
def api_quiz_stop() -> Dict[str, Any]:
    return service.stop_quiz()


@app.post("/api/logs/clear")
def api_logs_clear() -> Dict[str, Any]:
    return service.clear_logs()


@app.get("/api/audio/{token}")
def api_audio(token: str, request: Request):
    audio_info = service.get_audio_source(token)
    if audio_info is None:
        raise HTTPException(status_code=404, detail="Audio track not found")

    source, file_path, stream_url = audio_info
    if source == "local":
        if not file_path or not os.path.isfile(file_path):
            raise HTTPException(status_code=404, detail="Audio file not found")
        return FileResponse(file_path)

    if not stream_url:
        raise HTTPException(status_code=404, detail="Stream URL unavailable")

    upstream_headers: Dict[str, str] = {}
    range_header = request.headers.get("range")
    if range_header:
        upstream_headers["Range"] = range_header

    try:
        upstream = requests.get(
            stream_url,
            headers=upstream_headers,
            stream=True,
            timeout=(10, 60),
        )
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"Upstream audio error: {exc}") from exc

    response_headers: Dict[str, str] = {}
    for hdr in ("Content-Length", "Content-Range", "Accept-Ranges"):
        val = upstream.headers.get(hdr)
        if val:
            response_headers[hdr] = val
    media_type = upstream.headers.get("Content-Type", "audio/mpeg")

    def _iter_chunks():
        try:
            for chunk in upstream.iter_content(chunk_size=65536):
                if chunk:
                    yield chunk
        finally:
            upstream.close()

    return StreamingResponse(
        _iter_chunks(),
        status_code=upstream.status_code,
        media_type=media_type,
        headers=response_headers,
    )
