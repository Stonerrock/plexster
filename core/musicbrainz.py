import re
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Dict, Optional, Tuple

import requests

from core.models import TrackInfo, is_placeholder_artist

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
    r"acoustic(?:\s+version)?|mono|stereo).*$",
    re.IGNORECASE,
)
_NON_ALNUM_RE = re.compile(r"[^\w\s]", re.UNICODE)


@dataclass
class MusicBrainzMatch:
    """Gefundene Original-Metadaten eines Tracks aus MusicBrainz oder iTunes."""

    year: Optional[int] = None
    artist: Optional[str] = None
    album: Optional[str] = None
    source: str = "musicbrainz"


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
    query_tokens = {t for t in norm_query.split() if len(t) > 1 and t not in stop_words}
    cand_tokens = {t for t in norm_candidate.split() if len(t) > 1 and t not in stop_words}
    if not query_tokens or not cand_tokens:
        return False

    overlap = len(query_tokens & cand_tokens)
    return overlap / len(query_tokens) >= 0.6


# Abwärtskompatible interne Aliase
_normalize_text = normalize_text
_extract_year = extract_year


def _escape_lucene(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _format_artist_credit(recording: dict) -> Optional[str]:
    credits = recording.get("artist-credit") or []
    parts = []
    for entry in credits:
        if isinstance(entry, dict):
            name = entry.get("name") or (entry.get("artist") or {}).get("name") or ""
            joinphrase = entry.get("joinphrase") or ""
            if name:
                parts.append(f"{name}{joinphrase}")
        elif isinstance(entry, str):
            parts.append(entry)
    result = "".join(parts).strip()
    return result or None


def _artist_matches(query_artist: str, recording: dict) -> bool:
    """Prüft, ob der Interpret des Treffers plausibel zum gesuchten Interpreten passt."""
    credit_str = _format_artist_credit(recording) or ""
    return artist_matches_name(query_artist, credit_str)


_GLOBAL_RATE_LOCK = threading.Lock()
_GLOBAL_LAST_REQUEST_END_TS = 0.0
_GLOBAL_COOLDOWN_UNTIL = 0.0


def _parse_retry_after(header_value: Optional[str], default_seconds: float = 10.0) -> float:
    """Parst optionalen Retry-After-Header und begrenzt die Cooldown-Dauer auf 10–30 Sek."""
    if not header_value:
        return default_seconds
    try:
        seconds = float(str(header_value).strip())
        return max(10.0, min(30.0, seconds))
    except (TypeError, ValueError):
        return default_seconds


class MusicBrainzClient:
    """Abfrage von Originaljahr, Band und Original-Album über die MusicBrainz API."""

    USER_AGENT = "Plexster/1.0 (https://github.com/Stonerrock/plexster)"
    ENDPOINT = "https://musicbrainz.org/ws/2/recording/"
    MIN_INTERVAL_SECONDS = 1.5  # strikt zwischen Ende einer Anfrage und Start der nächsten
    RETRY_DELAY_SECONDS = 2.5   # 1 automatischer Retry bei HTTP 503/429
    RATE_LIMIT_COOLDOWN_SECONDS = 10.0
    REQUEST_TIMEOUT_SECONDS = 6.0
    MIN_SCORE = 80
    MIN_SCORE_NO_ARTIST = 90

    def __init__(self, session: Optional[requests.Session] = None):
        self._session = session or requests.Session()
        if hasattr(self._session, "headers") and isinstance(self._session.headers, dict):
            self._session.headers["User-Agent"] = self.USER_AGENT
        self._cache_lock = threading.Lock()
        self._cache: Dict[Tuple[str, str, Optional[int]], Optional[MusicBrainzMatch]] = {}

    @staticmethod
    def reset_global_rate_state() -> None:
        """Setzt den prozessweiten Rate-Limit-/Cooldown-Status zurück (z. B. für Tests)."""
        global _GLOBAL_LAST_REQUEST_END_TS, _GLOBAL_COOLDOWN_UNTIL
        with _GLOBAL_RATE_LOCK:
            _GLOBAL_LAST_REQUEST_END_TS = 0.0
            _GLOBAL_COOLDOWN_UNTIL = 0.0

    def _sleep_interruptible(self, seconds: float, stop_event: Optional[threading.Event]) -> bool:
        """Wartet `seconds` Sekunden; gibt False zurück, falls `stop_event` ausgelöst wurde."""
        if seconds <= 0:
            return True
        if stop_event is not None:
            return not stop_event.wait(seconds)
        time.sleep(seconds)
        return True

    def _do_request(self, params: dict, headers: dict, log_cb: Optional[Callable[[str], None]]):
        global _GLOBAL_LAST_REQUEST_END_TS
        try:
            return self._session.get(
                self.ENDPOINT,
                params=params,
                headers=headers,
                timeout=self.REQUEST_TIMEOUT_SECONDS,
            )
        except requests.RequestException as e:
            if log_cb:
                log_cb(f"MusicBrainz nicht erreichbar ({e.__class__.__name__}) – prüfe Fallback.")
            return None
        finally:
            _GLOBAL_LAST_REQUEST_END_TS = time.monotonic()

    def _query_recordings(
        self,
        query: str,
        stop_event: Optional[threading.Event],
        log_cb: Optional[Callable[[str], None]],
    ) -> Optional[list]:
        global _GLOBAL_COOLDOWN_UNTIL

        params = {
            "query": query,
            "fmt": "json",
            "limit": 10,
        }
        headers = {
            "User-Agent": self.USER_AGENT,
            "Accept": "application/json",
        }

        # Lock umschließt Wartezeit, Anfrage und optionalen Retry -> strikt serialisiert
        with _GLOBAL_RATE_LOCK:
            now = time.monotonic()
            if now < _GLOBAL_COOLDOWN_UNTIL:
                if log_cb:
                    remaining = max(1, int(_GLOBAL_COOLDOWN_UNTIL - now))
                    log_cb(f"MusicBrainz pausiert (noch ~{remaining}s) – prüfe Fallback.")
                return None

            elapsed = now - _GLOBAL_LAST_REQUEST_END_TS
            wait_time = self.MIN_INTERVAL_SECONDS - elapsed
            if not self._sleep_interruptible(wait_time, stop_event):
                return None

            # Nach dem Warten erneut Cooldown prüfen
            now = time.monotonic()
            if now < _GLOBAL_COOLDOWN_UNTIL:
                if log_cb:
                    remaining = max(1, int(_GLOBAL_COOLDOWN_UNTIL - now))
                    log_cb(f"MusicBrainz pausiert (noch ~{remaining}s) – prüfe Fallback.")
                return None

            response = self._do_request(params, headers, log_cb)
            if response is None:
                return None

            # Bei HTTP 503/429 genau 1 automatischen Wiederholungsversuch nach 2,5 Sek. ausführen
            if response.status_code in (429, 503):
                if log_cb:
                    log_cb(
                        f"MusicBrainz HTTP {response.status_code} – "
                        f"1 Wiederholungsversuch in {self.RETRY_DELAY_SECONDS:.1f}s …"
                    )
                if not self._sleep_interruptible(self.RETRY_DELAY_SECONDS, stop_event):
                    return None
                response = self._do_request(params, headers, log_cb)
                if response is None:
                    return None

            if response.status_code in (429, 503):
                retry_after = (getattr(response, "headers", None) or {}).get("Retry-After")
                cooldown = _parse_retry_after(retry_after, default_seconds=self.RATE_LIMIT_COOLDOWN_SECONDS)
                _GLOBAL_COOLDOWN_UNTIL = time.monotonic() + cooldown
                if log_cb:
                    log_cb(
                        f"MusicBrainz weiterhin HTTP {response.status_code} nach Retry "
                        f"– Cooldown ({int(cooldown)}s), prüfe Fallback."
                    )
                return None

            if response.status_code != 200:
                if log_cb:
                    log_cb(f"MusicBrainz Hinweis: HTTP {response.status_code} – prüfe Fallback.")
                return None

            try:
                data = response.json()
            except ValueError:
                if log_cb:
                    log_cb("MusicBrainz Hinweis: Ungültige Antwort – prüfe Fallback.")
                return None
            return data.get("recordings") or []

    def _extract_match(self, artist_query: Optional[str], recordings: list) -> Optional[MusicBrainzMatch]:
        max_year = datetime.now().year
        min_score = self.MIN_SCORE if artist_query else self.MIN_SCORE_NO_ARTIST

        matched_recs = []
        years = []
        # Kandidaten-Tupel: (priorität, jahr, album_titel)
        album_candidates = []

        for rec in recordings:
            try:
                score = int(rec.get("score", 0))
            except (TypeError, ValueError):
                score = 0
            if score < min_score:
                continue
            if artist_query and not _artist_matches(artist_query, rec):
                continue

            rec_year = _extract_year(rec.get("first-release-date"), max_year)
            if rec_year is not None:
                years.append(rec_year)

            matched_recs.append((score, rec_year or 9999, rec))

            for rel in rec.get("releases") or []:
                status = str(rel.get("status", "")).lower()
                if status == "bootleg":
                    continue
                rel_year = _extract_year(rel.get("date"), max_year)
                if rel_year is not None:
                    years.append(rel_year)

                rel_title = (rel.get("title") or "").strip()
                if not rel_title:
                    continue
                rg = rel.get("release-group") or {}
                primary = str(rg.get("primary-type", "")).lower()
                secondary = [str(s).lower() for s in (rg.get("secondary-types") or [])]
                is_compilation = "compilation" in secondary

                if status == "official" and primary == "album" and not is_compilation:
                    prio = 0
                elif status == "official" and not is_compilation:
                    prio = 1
                else:
                    prio = 2

                album_candidates.append((prio, rel_year or 9999, rel_title))

        if not matched_recs:
            return None

        # Besten Künstler vom höchsten Score (bei Gleichstand frühestes Jahr) wählen
        matched_recs.sort(key=lambda item: (-item[0], item[1]))
        best_artist = None
        for _score, _yr, rec in matched_recs:
            candidate_artist = _format_artist_credit(rec)
            if candidate_artist and not is_placeholder_artist(candidate_artist):
                best_artist = candidate_artist
                break

        best_album = None
        if album_candidates:
            album_candidates.sort(key=lambda item: (item[0], item[1]))
            best_album = album_candidates[0][2]

        earliest_year = min(years) if years else None
        if earliest_year is None and best_artist is None and best_album is None:
            return None
        return MusicBrainzMatch(
            year=earliest_year,
            artist=best_artist,
            album=best_album,
            source="musicbrainz",
        )

    def lookup_track_info(
        self,
        artist: str,
        title: str,
        tag_year: Optional[int] = None,
        stop_event: Optional[threading.Event] = None,
        log_cb: Optional[Callable[[str], None]] = None,
    ) -> Optional[MusicBrainzMatch]:
        """Sucht Originaljahr, Interpret und Album mit Cache und Rate-Limit."""
        artist_clean = (artist or "").strip()
        title_clean = (title or "").strip()
        if not title_clean:
            return None

        has_real_artist = bool(artist_clean) and not is_placeholder_artist(artist_clean)
        cleaned_title = clean_title_for_search(title_clean)
        cache_artist = _normalize_text(artist_clean) if has_real_artist else ""
        cache_year = tag_year if not has_real_artist else None
        cache_key = (cache_artist, _normalize_text(cleaned_title), cache_year)

        with self._cache_lock:
            if cache_key in self._cache:
                return self._cache[cache_key]

        if has_real_artist:
            query = f'artist:"{_escape_lucene(artist_clean)}" AND recording:"{_escape_lucene(cleaned_title)}"'
            recordings = self._query_recordings(query, stop_event, log_cb)
            if recordings is None:
                return None
            match = self._extract_match(artist_clean, recordings)

            if match is None and cleaned_title != title_clean and (stop_event is None or not stop_event.is_set()):
                fallback_q = f'artist:"{_escape_lucene(artist_clean)}" AND recording:"{_escape_lucene(title_clean)}"'
                fallback_recs = self._query_recordings(fallback_q, stop_event, log_cb)
                if fallback_recs is not None:
                    match = self._extract_match(artist_clean, fallback_recs)
        else:
            # Sampler ohne echten Interpreten (z. B. Various Artists ohne originalTitle)
            if tag_year is not None:
                query = f'recording:"{_escape_lucene(cleaned_title)}" AND date:{tag_year}*'
            else:
                query = f'recording:"{_escape_lucene(cleaned_title)}"'
            recordings = self._query_recordings(query, stop_event, log_cb)
            if recordings is None:
                return None
            match = self._extract_match(None, recordings)

            if match is None and tag_year is not None and (stop_event is None or not stop_event.is_set()):
                fallback_q = f'recording:"{_escape_lucene(cleaned_title)}"'
                fallback_recs = self._query_recordings(fallback_q, stop_event, log_cb)
                if fallback_recs is not None:
                    match = self._extract_match(None, fallback_recs)

        with self._cache_lock:
            self._cache[cache_key] = match
        return match

    def lookup_original_year(
        self,
        artist: str,
        title: str,
        stop_event: Optional[threading.Event] = None,
        log_cb: Optional[Callable[[str], None]] = None,
    ) -> Optional[int]:
        match = self.lookup_track_info(artist, title, stop_event=stop_event, log_cb=log_cb)
        return match.year if match else None

    def enrich_track(
        self,
        track: TrackInfo,
        stop_event: Optional[threading.Event] = None,
        log_cb: Optional[Callable[[str], None]] = None,
        update_year: bool = True,
        update_sampler_metadata: bool = True,
    ) -> TrackInfo:
        """Reichert einen Track mit Originaljahr und bei Samplern auch Band/Album an."""
        match = self.lookup_track_info(
            track.artist,
            track.title,
            tag_year=track.tag_year,
            stop_event=stop_event,
            log_cb=log_cb,
        )
        if match is None:
            track.year_source = "tag" if track.tag_year is not None else "unknown"
            return track

        notes = []
        if update_year and match.year is not None and (track.tag_year is None or match.year < track.tag_year):
            track.original_year = match.year
            track.year_source = "musicbrainz"
            if track.tag_year is not None:
                notes.append(f"Jahr {match.year} (Tag: {track.tag_year})")
            else:
                notes.append(f"Jahr {match.year}")
        else:
            track.year_source = "tag" if track.tag_year is not None else "unknown"

        if update_sampler_metadata and track.is_sampler:
            if is_placeholder_artist(track.artist) and match.artist:
                track.original_artist = match.artist
                track.metadata_from_musicbrainz = True
                notes.append(f"Band: {match.artist}")
            if match.album:
                track.original_album = match.album
                track.metadata_from_musicbrainz = True
                notes.append(f"Album: {match.album}")

        if notes and log_cb:
            log_cb(f"MusicBrainz: '{track.title}' → " + ", ".join(notes))

        return track
