import re
import threading
import time
from datetime import datetime
from typing import Callable, Dict, Optional, Tuple

import requests

from core.models import TrackInfo

_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")

# Konservative Muster für typische Re-Release-/Edit-Zusätze in Songtiteln
_BRACKET_SUFFIX_RE = re.compile(
    r"\s*[\(\[]"
    r"[^\)\]]*(?:remaster(?:ed)?|radio\s*edit|single\s*version|album\s*version|"
    r"deluxe|edition|bonus\s*track|anniversary|mono|stereo|re-?recorded|live|"
    r"acoustic|explicit|clean|demo|version|mix|edit)[^\)\]]*"
    r"[\)\]]",
    re.IGNORECASE,
)
_DASH_SUFFIX_RE = re.compile(
    r"\s+-\s+(?:\d{4}\s+)?(?:remaster(?:ed)?|radio\s*edit|single\s*version|"
    r"album\s*version|deluxe\s*edition|bonus\s*track|live(?:\s+at\b.*)?|"
    r"acoustic(?:\s+version)?|mono|stereo).*$",
    re.IGNORECASE,
)
_NON_ALNUM_RE = re.compile(r"[^\w\s]", re.UNICODE)


def clean_title_for_search(title: str) -> str:
    """Entfernt übliche Remaster-/Edition-Suffixe für eine treffsichere Suche."""
    cleaned = _BRACKET_SUFFIX_RE.sub("", title)
    cleaned = _DASH_SUFFIX_RE.sub("", cleaned)
    cleaned = " ".join(cleaned.split()).strip(" -")
    return cleaned or title.strip()


def _normalize_text(text: str) -> str:
    text = text.lower().strip()
    text = _NON_ALNUM_RE.sub(" ", text)
    return " ".join(text.split())


def _extract_year(date_str: Optional[str], max_year: int) -> Optional[int]:
    if not date_str:
        return None
    match = _YEAR_RE.search(str(date_str))
    if not match:
        return None
    year = int(match.group(1))
    if 1900 <= year <= max_year:
        return year
    return None


def _escape_lucene(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _artist_matches(query_artist: str, recording: dict) -> bool:
    """Prüft, ob der Interpret des Treffers plausibel zum gesuchten Interpreten passt."""
    norm_query = _normalize_text(query_artist)
    if not norm_query:
        return False
    query_tokens = set(norm_query.split())

    credits = recording.get("artist-credit") or []
    credit_names = []
    for entry in credits:
        if isinstance(entry, dict):
            name = entry.get("name") or (entry.get("artist") or {}).get("name") or ""
            if name:
                credit_names.append(name)
        elif isinstance(entry, str):
            credit_names.append(entry)

    combined = _normalize_text(" ".join(credit_names))
    if not combined:
        return False
    if norm_query == combined or norm_query in combined or combined in norm_query:
        return True

    credit_tokens = set(combined.split())
    # Ignoriere kurze Füllwörter bei der Überschneidung
    meaningful_query = {t for t in query_tokens if len(t) > 1 and t not in {"the", "and", "feat", "ft"}}
    meaningful_credit = {t for t in credit_tokens if len(t) > 1 and t not in {"the", "and", "feat", "ft"}}
    if not meaningful_query or not meaningful_credit:
        return False

    overlap = len(meaningful_query & meaningful_credit)
    return overlap / len(meaningful_query) >= 0.6


class MusicBrainzClient:
    """Abfrage des frühesten Original-Erscheinungsjahres über die MusicBrainz API."""

    USER_AGENT = "Plexster/1.1 (https://github.com/Stonerrock/plexster)"
    ENDPOINT = "https://musicbrainz.org/ws/2/recording/"
    MIN_INTERVAL_SECONDS = 1.1
    REQUEST_TIMEOUT_SECONDS = 6.0
    MIN_SCORE = 80

    def __init__(self, session: Optional[requests.Session] = None):
        self._session = session or requests.Session()
        self._lock = threading.Lock()
        self._last_request_ts = 0.0
        self._cache: Dict[Tuple[str, str], Optional[int]] = {}

    def _wait_rate_limit(self, stop_event: Optional[threading.Event]) -> bool:
        """Wartet thread-sicher bis zum nächsten erlaubten Request (<= 1/Sek.)."""
        with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_request_ts
            wait_time = self.MIN_INTERVAL_SECONDS - elapsed
            if wait_time > 0:
                if stop_event is not None:
                    if stop_event.wait(wait_time):
                        return False
                else:
                    time.sleep(wait_time)
            self._last_request_ts = time.monotonic()
        return True

    def _query_recordings(
        self,
        artist: str,
        title: str,
        stop_event: Optional[threading.Event],
        log_cb: Optional[Callable[[str], None]],
    ) -> Optional[list]:
        if not self._wait_rate_limit(stop_event):
            return None

        query = f'artist:"{_escape_lucene(artist)}" AND recording:"{_escape_lucene(title)}"'
        params = {
            "query": query,
            "fmt": "json",
            "limit": 10,
        }
        headers = {
            "User-Agent": self.USER_AGENT,
            "Accept": "application/json",
        }
        try:
            response = self._session.get(
                self.ENDPOINT,
                params=params,
                headers=headers,
                timeout=self.REQUEST_TIMEOUT_SECONDS,
            )
            if response.status_code != 200:
                if log_cb:
                    log_cb(f"MusicBrainz Hinweis: HTTP {response.status_code} – nutze Tag-Jahr.")
                return None
            data = response.json()
            return data.get("recordings") or []
        except requests.RequestException as e:
            if log_cb:
                log_cb(f"MusicBrainz nicht erreichbar ({e.__class__.__name__}) – nutze Tag-Jahr.")
            return None
        except ValueError:
            if log_cb:
                log_cb("MusicBrainz Hinweis: Ungültige Antwort – nutze Tag-Jahr.")
            return None

    def _earliest_year_from_recordings(self, artist: str, recordings: list) -> Optional[int]:
        max_year = datetime.now().year
        years = []

        for rec in recordings:
            try:
                score = int(rec.get("score", 0))
            except (TypeError, ValueError):
                score = 0
            if score < self.MIN_SCORE:
                continue
            if not _artist_matches(artist, rec):
                continue

            rec_year = _extract_year(rec.get("first-release-date"), max_year)
            if rec_year is not None:
                years.append(rec_year)

            for rel in rec.get("releases") or []:
                status = str(rel.get("status", "")).lower()
                if status == "bootleg":
                    continue
                rel_year = _extract_year(rel.get("date"), max_year)
                if rel_year is not None:
                    years.append(rel_year)

        return min(years) if years else None

    def lookup_original_year(
        self,
        artist: str,
        title: str,
        stop_event: Optional[threading.Event] = None,
        log_cb: Optional[Callable[[str], None]] = None,
    ) -> Optional[int]:
        """Sucht das früheste Erstveröffentlichungsjahr mit Cache und Rate-Limit."""
        artist_clean = (artist or "").strip()
        title_clean = (title or "").strip()
        if not artist_clean or not title_clean or artist_clean.lower() == "unbekannt":
            return None

        cleaned_title = clean_title_for_search(title_clean)
        cache_key = (_normalize_text(artist_clean), _normalize_text(cleaned_title))
        with self._lock:
            if cache_key in self._cache:
                return self._cache[cache_key]

        recordings = self._query_recordings(artist_clean, cleaned_title, stop_event, log_cb)
        if recordings is None:
            # Bei Abbruch oder Netzwerkfehler nicht dauerhaft negativ cachen
            return None

        year = self._earliest_year_from_recordings(artist_clean, recordings)

        # Falls der bereinigte Titel keinen Treffer lieferte, Originaltitel als Fallback testen
        if year is None and cleaned_title != title_clean and (stop_event is None or not stop_event.is_set()):
            fallback_recordings = self._query_recordings(artist_clean, title_clean, stop_event, log_cb)
            if fallback_recordings is not None:
                year = self._earliest_year_from_recordings(artist_clean, fallback_recordings)

        with self._lock:
            self._cache[cache_key] = year
        return year

    def enrich_track(
        self,
        track: TrackInfo,
        stop_event: Optional[threading.Event] = None,
        log_cb: Optional[Callable[[str], None]] = None,
    ) -> TrackInfo:
        """Reichert einen Track mit dem Originaljahr aus MusicBrainz an, sofern plausibel älter."""
        mb_year = self.lookup_original_year(
            track.artist,
            track.title,
            stop_event=stop_event,
            log_cb=log_cb,
        )
        if mb_year is not None and (track.tag_year is None or mb_year < track.tag_year):
            track.original_year = mb_year
            track.year_source = "musicbrainz"
            if log_cb:
                if track.tag_year is not None:
                    log_cb(
                        f"MusicBrainz: '{track.title}' → Originaljahr {mb_year} (Tag: {track.tag_year})"
                    )
                else:
                    log_cb(f"MusicBrainz: '{track.title}' → Jahr {mb_year} ergänzt")
        else:
            track.year_source = "tag" if track.tag_year is not None else "unknown"
        return track
