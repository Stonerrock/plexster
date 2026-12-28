from collections import deque
from dataclasses import dataclass
import re
import threading
import time
from datetime import datetime
from typing import Callable, Deque, Dict, Optional, Tuple

import requests

from core.i18n import t
from core.models import is_placeholder_artist
from core.version import APP_VERSION

_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")

# Konservative Muster für typische Re-Release-/Edit-Zusätze in Songtiteln
_BRACKET_SUFFIX_RE = re.compile(
    r"\s*[\(\[]"
    r"[^\)\]]*(?:remaster(?:ed)?|radio\s*edit|single\s*version|album\s*version|"
    r"deluxe|edition|bonus(?:\s*track)?|anniversary|mono|stereo|re-?recorded|live|"
    r"acoustic|explicit|clean|demo|version|mix|edit)[^\)\]]*"
    r"[\)\]]",
    re.IGNORECASE,
)
_DASH_SUFFIX_RE = re.compile(
    r"\s+-\s+(?:\d{4}\s+)?(?:remaster(?:ed)?|radio\s*edit|single\s*version|"
    r"album\s*version|deluxe\s*edition|bonus(?:\s*track)?|live(?:\s+at\b.*)?|"
    r"acoustic(?:\s*version)?|mono|stereo).*$",
    re.IGNORECASE,
)
_NON_ALNUM_RE = re.compile(r"[^\w\s]", re.UNICODE)


@dataclass
class TrackMatch:
    """Gefundene Original-Metadaten eines Tracks aus der Apple iTunes Search API."""

    year: Optional[int] = None
    artist: Optional[str] = None
    album: Optional[str] = None
    source: str = "itunes"


def clean_title_for_search(title: str) -> str:
    """Entfernt übliche Remaster-/Edition-/Bonus-Suffixe für eine treffsichere Suche."""
    cleaned = _BRACKET_SUFFIX_RE.sub("", title)
    cleaned = _DASH_SUFFIX_RE.sub("", cleaned)
    cleaned = " ".join(cleaned.split()).strip(" -")
    return cleaned or title.strip()


def normalize_text(text: str) -> str:
    text = (text or "").lower().strip()
    text = _NON_ALNUM_RE.sub(" ", text)
    return " ".join(text.split())


def extract_year(date_str: Optional[str], max_year: int) -> Optional[int]:
    if not date_str:
        return None
    match = _YEAR_RE.search(str(date_str))
    if not match:
        return None
    year = int(match.group(1))
    if 1900 <= year <= max_year:
        return year
    return None


def artist_matches_name(query_artist: str, candidate_artist: str) -> bool:
    """Prüft, ob zwei Interpretennamen plausibel übereinstimmen."""
    norm_query = normalize_text(query_artist)
    norm_candidate = normalize_text(candidate_artist)
    if not norm_query or not norm_candidate:
        return False
    if norm_query == norm_candidate or norm_query in norm_candidate or norm_candidate in norm_query:
        return True

    stop_words = {"the", "and", "feat", "ft", "featuring"}
    query_tokens = {tok for tok in norm_query.split() if len(tok) > 1 and tok not in stop_words}
    cand_tokens = {tok for tok in norm_candidate.split() if len(tok) > 1 and tok not in stop_words}
    if not query_tokens or not cand_tokens:
        return False

    overlap = len(query_tokens & cand_tokens)
    return overlap / len(query_tokens) >= 0.6


_ITUNES_RATE_LOCK = threading.Lock()
_ITUNES_LAST_REQUEST_END_TS = 0.0
_ITUNES_COOLDOWN_UNTIL = 0.0
_ITUNES_REQUEST_TIMESTAMPS: Deque[float] = deque()


def _parse_retry_after(header_value: Optional[str], default_seconds: float = 15.0) -> float:
    if not header_value:
        return default_seconds
    try:
        seconds = float(str(header_value).strip())
        return max(5.0, min(30.0, seconds))
    except (TypeError, ValueError):
        return default_seconds


def _prune_window(now: float, window_seconds: float) -> None:
    cutoff = now - window_seconds
    while _ITUNES_REQUEST_TIMESTAMPS and _ITUNES_REQUEST_TIMESTAMPS[0] <= cutoff:
        _ITUNES_REQUEST_TIMESTAMPS.popleft()


def _title_matches(query_title: str, candidate_title: str, require_exact: bool = False) -> bool:
    """Prüft nach Bereinigung von Zusätzen, ob zwei Songtitel übereinstimmen."""
    norm_query = normalize_text(clean_title_for_search(query_title))
    norm_cand = normalize_text(clean_title_for_search(candidate_title))
    if not norm_query or not norm_cand:
        return False
    if norm_query == norm_cand:
        return True
    if require_exact:
        return False

    query_tokens = norm_query.split()
    # Bei 1-Wort-Titeln (z. B. "Time") exakte Übereinstimmung verlangen,
    # um Fehltreffer wie "Time After Time" zu vermeiden.
    if len(query_tokens) < 2:
        return False

    q_set = set(query_tokens)
    c_set = set(norm_cand.split())
    if not q_set or not c_set:
        return False
    overlap = len(q_set & c_set)
    return overlap / len(q_set) >= 0.75 and len(c_set) <= len(q_set) + 2


def _is_compilation_album(name: str) -> bool:
    low = (name or "").lower()
    keywords = (
        "greatest hits",
        "best of",
        "compilation",
        "bravo hits",
        "fetenhits",
        "anthology",
        "collection",
        "now that's what",
    )
    return any(k in low for k in keywords)


class ITunesClient:
    """Optionale Abfrage des frühesten Erscheinungsjahres über die Apple iTunes Search API."""

    USER_AGENT = f"Plexster/{APP_VERSION} ( https://github.com/Stonerrock/plexster )"
    ENDPOINT = "https://itunes.apple.com/search"
    MIN_INTERVAL_SECONDS = 3.1  # mind. 3,1 Sek. End-zu-Start-Abstand
    MAX_REQUESTS_PER_WINDOW = 20  # hartes Limit: max. 20 Anfragen / 60 Sekunden
    WINDOW_SECONDS = 60.0
    RATE_LIMIT_COOLDOWN_SECONDS = 15.0
    REQUEST_TIMEOUT_SECONDS = 6.0

    def __init__(self, session: Optional[requests.Session] = None):
        self._session = session or requests.Session()
        if hasattr(self._session, "headers") and isinstance(self._session.headers, dict):
            self._session.headers["User-Agent"] = self.USER_AGENT
        self._cache_lock = threading.Lock()
        self._cache: Dict[Tuple[str, str, Optional[int]], Optional[TrackMatch]] = {}

    @staticmethod
    def reset_global_rate_state() -> None:
        """Setzt den prozessweiten iTunes-Rate-Limit-/Cooldown-Status zurück (z. B. für Tests)."""
        global _ITUNES_LAST_REQUEST_END_TS, _ITUNES_COOLDOWN_UNTIL
        with _ITUNES_RATE_LOCK:
            _ITUNES_LAST_REQUEST_END_TS = 0.0
            _ITUNES_COOLDOWN_UNTIL = 0.0
            _ITUNES_REQUEST_TIMESTAMPS.clear()

    def _query_songs(
        self,
        term: str,
        stop_event: Optional[threading.Event],
        log_cb: Optional[Callable[[str], None]],
    ) -> Optional[list]:
        global _ITUNES_LAST_REQUEST_END_TS, _ITUNES_COOLDOWN_UNTIL

        params = {
            "term": term,
            "entity": "song",
            "limit": 15,
        }
        headers = {
            "User-Agent": self.USER_AGENT,
            "Accept": "application/json",
        }

        # Lock umschließt Cooldown-, Sliding-Window-, Abstands-Prüfung und den HTTP-Request,
        # damit niemals zwei Anfragen parallel laufen oder das 20/Min.-Limit gerissen wird.
        with _ITUNES_RATE_LOCK:
            now = time.monotonic()
            if now < _ITUNES_COOLDOWN_UNTIL:
                if log_cb:
                    remaining = max(1, int(_ITUNES_COOLDOWN_UNTIL - now))
                    log_cb(t("log.itunes_paused", seconds=remaining))
                return None

            _prune_window(now, self.WINDOW_SECONDS)
            if len(_ITUNES_REQUEST_TIMESTAMPS) >= self.MAX_REQUESTS_PER_WINDOW:
                if log_cb:
                    log_cb(t("log.itunes_limit"))
                return None

            elapsed = now - _ITUNES_LAST_REQUEST_END_TS
            wait_time = self.MIN_INTERVAL_SECONDS - elapsed
            if wait_time > 0:
                if stop_event is not None:
                    if stop_event.wait(wait_time):
                        return None
                else:
                    time.sleep(wait_time)

            # Nach dem Warten erneut Cooldown und Sliding Window strikt prüfen
            now = time.monotonic()
            if now < _ITUNES_COOLDOWN_UNTIL:
                if log_cb:
                    remaining = max(1, int(_ITUNES_COOLDOWN_UNTIL - now))
                    log_cb(t("log.itunes_paused", seconds=remaining))
                return None

            _prune_window(now, self.WINDOW_SECONDS)
            if len(_ITUNES_REQUEST_TIMESTAMPS) >= self.MAX_REQUESTS_PER_WINDOW:
                if log_cb:
                    log_cb(t("log.itunes_limit"))
                return None

            _ITUNES_REQUEST_TIMESTAMPS.append(now)
            try:
                response = self._session.get(
                    self.ENDPOINT,
                    params=params,
                    headers=headers,
                    timeout=self.REQUEST_TIMEOUT_SECONDS,
                )
            except requests.RequestException as e:
                if log_cb:
                    log_cb(t("log.itunes_unreachable", error=e.__class__.__name__))
                return None
            finally:
                _ITUNES_LAST_REQUEST_END_TS = time.monotonic()

            if response.status_code in (403, 429, 503):
                retry_after = (getattr(response, "headers", None) or {}).get("Retry-After")
                cooldown = _parse_retry_after(retry_after, default_seconds=self.RATE_LIMIT_COOLDOWN_SECONDS)
                _ITUNES_COOLDOWN_UNTIL = time.monotonic() + cooldown
                if log_cb:
                    log_cb(t("log.itunes_cooldown", status=response.status_code, cooldown=int(cooldown)))
                return None
            if response.status_code != 200:
                if log_cb:
                    log_cb(t("log.itunes_http", status=response.status_code))
                return None
            try:
                data = response.json()
            except ValueError:
                if log_cb:
                    log_cb(t("log.itunes_invalid_json"))
                return None
            return data.get("results") or []

    def _extract_match(
        self,
        artist_query: Optional[str],
        title_query: str,
        results: list,
        tag_year: Optional[int] = None,
    ) -> Optional[TrackMatch]:
        max_year = datetime.now().year
        matched = []
        years = []
        album_candidates = []

        for item in results:
            if not isinstance(item, dict):
                continue
            kind = str(item.get("kind", "")).lower()
            if kind and kind != "song":
                continue

            cand_artist = str(item.get("artistName") or "").strip()
            cand_title = str(item.get("trackName") or "").strip()
            if not cand_title or not cand_artist or is_placeholder_artist(cand_artist):
                continue

            if artist_query:
                if not artist_matches_name(artist_query, cand_artist):
                    continue
                if not _title_matches(title_query, cand_title, require_exact=False):
                    continue
            else:
                if not _title_matches(title_query, cand_title, require_exact=True):
                    continue

            rel_year = extract_year(item.get("releaseDate"), max_year)
            if rel_year is not None:
                years.append(rel_year)

            year_dist = abs(rel_year - tag_year) if (rel_year is not None and tag_year is not None) else 9999
            matched.append((year_dist, rel_year or 9999, cand_artist))

            album_name = str(item.get("collectionName") or "").strip()
            if album_name:
                prio = 1 if _is_compilation_album(album_name) else 0
                album_candidates.append((prio, rel_year or 9999, album_name))

        if not matched:
            return None

        matched.sort(key=lambda entry: (entry[0], entry[1]))
        best_artist = matched[0][2]

        best_album = None
        if album_candidates:
            album_candidates.sort(key=lambda entry: (entry[0], entry[1]))
            best_album = album_candidates[0][2]

        earliest_year = min(years) if years else None
        if earliest_year is None and best_artist is None and best_album is None:
            return None
        return TrackMatch(
            year=earliest_year,
            artist=best_artist,
            album=best_album,
            source="itunes",
        )

    def lookup_track_info(
        self,
        artist: str,
        title: str,
        tag_year: Optional[int] = None,
        stop_event: Optional[threading.Event] = None,
        log_cb: Optional[Callable[[str], None]] = None,
    ) -> Optional[TrackMatch]:
        """Sucht Originaljahr, Interpret und Album über die Apple iTunes Search API."""
        artist_clean = (artist or "").strip()
        title_clean = (title or "").strip()
        if not title_clean:
            return None

        has_real_artist = bool(artist_clean) and not is_placeholder_artist(artist_clean)
        cleaned_title = clean_title_for_search(title_clean)
        cache_artist = normalize_text(artist_clean) if has_real_artist else ""
        cache_year = tag_year if not has_real_artist else None
        cache_key = (cache_artist, normalize_text(cleaned_title), cache_year)

        with self._cache_lock:
            if cache_key in self._cache:
                return self._cache[cache_key]

        term = f"{artist_clean} {cleaned_title}" if has_real_artist else cleaned_title
        results = self._query_songs(term, stop_event, log_cb)
        if results is None:
            return None

        match = self._extract_match(
            artist_clean if has_real_artist else None,
            cleaned_title,
            results,
            tag_year=tag_year,
        )

        with self._cache_lock:
            self._cache[cache_key] = match
        return match
