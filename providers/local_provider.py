import os
import re
from datetime import datetime
from typing import List, Optional, Tuple

from mutagen import File as MutagenFile

from core.i18n import t
from core.models import MusicLibrary, TrackInfo, is_placeholder_album, is_sampler_track
from providers.base import MusicProvider

SUPPORTED_EXTENSIONS = {".mp3", ".flac", ".m4a", ".ogg", ".wav"}

_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")
_TRACK_PREFIX_RE = re.compile(r"^\s*\d{1,3}\s*[-._)]\s*")


def _extract_first_str(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        if not value:
            return ""
        value = value[0]
    if hasattr(value, "text"):
        texts = getattr(value, "text", None)
        if isinstance(texts, (list, tuple)) and texts:
            value = texts[0]
    return str(value).strip()


def _parse_year(raw_value) -> Optional[int]:
    text = _extract_first_str(raw_value)
    if not text:
        return None
    match = _YEAR_RE.search(text)
    if not match:
        return None
    year = int(match.group(1))
    max_year = datetime.now().year
    if 1900 <= year <= max_year:
        return year
    return None


def _fallback_from_filename(file_path: str) -> Tuple[str, str]:
    stem = os.path.splitext(os.path.basename(file_path))[0]
    stem = _TRACK_PREFIX_RE.sub("", stem).strip()
    if " - " in stem:
        artist_part, title_part = stem.split(" - ", 1)
        artist = artist_part.strip() or t("common.unknown")
        title = title_part.strip() or stem
        return artist, title
    return t("common.unknown"), stem or os.path.basename(file_path)


def _read_audio_tags(file_path: str) -> Tuple[str, str, str, str, Optional[int], bool]:
    """Liest Interpret, Album-Interpret, Titel, Album, Jahr und Sampler-Flag via mutagen."""
    title = ""
    artist = ""
    album_artist = ""
    raw_album = ""
    year: Optional[int] = None

    # 1. Versuch: einheitliche Easy-Tags
    try:
        audio_easy = MutagenFile(file_path, easy=True)
        if audio_easy is not None and audio_easy.tags:
            tags = audio_easy.tags
            title = _extract_first_str(tags.get("title"))
            artist = _extract_first_str(tags.get("artist"))
            album_artist = _extract_first_str(tags.get("albumartist"))
            raw_album = _extract_first_str(tags.get("album"))
            for key in ("originaldate", "originalyear", "date", "year"):
                year = _parse_year(tags.get(key))
                if year is not None:
                    break
    except Exception:
        pass

    # 2. Fallback: Format-spezifische Raw-Tags (z. B. WAV-ID3, MP4-Atoms, ältere ID3-Frames)
    if not title or not artist or not album_artist or not raw_album or year is None:
        try:
            audio_raw = MutagenFile(file_path)
            if audio_raw is not None and audio_raw.tags:
                tags = audio_raw.tags
                if not title:
                    for key in ("TIT2", "\xa9nam", "title", "TITLE"):
                        title = _extract_first_str(tags.get(key))
                        if title:
                            break
                if not artist:
                    for key in ("TPE1", "\xa9ART", "artist", "ARTIST"):
                        artist = _extract_first_str(tags.get(key))
                        if artist:
                            break
                if not album_artist:
                    for key in ("TPE2", "aART", "albumartist", "ALBUMARTIST"):
                        album_artist = _extract_first_str(tags.get(key))
                        if album_artist:
                            break
                if not raw_album:
                    for key in ("TALB", "\xa9alb", "album", "ALBUM"):
                        raw_album = _extract_first_str(tags.get(key))
                        if raw_album:
                            break
                if year is None:
                    for key in ("TDOR", "TORY", "TDRC", "TYER", "\xa9day", "date", "DATE", "year", "YEAR"):
                        year = _parse_year(tags.get(key))
                        if year is not None:
                            break
        except Exception:
            pass

    if not artist and album_artist:
        artist = album_artist

    fb_artist, fb_title = _fallback_from_filename(file_path)
    if not artist:
        artist = fb_artist
    if not title:
        title = fb_title

    album = "" if is_placeholder_album(raw_album) else raw_album
    sampler = is_sampler_track(album_artist, artist, raw_album)
    return artist, album_artist, title, album, year, sampler


class LocalFolderProvider(MusicProvider):
    """Musikquelle für einen lokalen Ordner inklusive aller Unterordner."""

    def scan_tracks(self, library: MusicLibrary) -> List[TrackInfo]:
        root_dir = library.id
        if not root_dir or not os.path.isdir(root_dir):
            raise FileNotFoundError(t("error.folder_not_found", path=root_dir))

        tracks: List[TrackInfo] = []
        for dirpath, _dirnames, filenames in os.walk(root_dir):
            for filename in filenames:
                ext = os.path.splitext(filename)[1].lower()
                if ext not in SUPPORTED_EXTENSIONS:
                    continue
                abs_path = os.path.abspath(os.path.join(dirpath, filename))
                artist, album_artist, title, album, tag_year, sampler = _read_audio_tags(abs_path)
                tracks.append(
                    TrackInfo(
                        id=abs_path,
                        title=title,
                        artist=artist,
                        album=album,
                        album_artist=album_artist,
                        is_sampler=sampler,
                        tag_year=tag_year,
                        year_source="tag" if tag_year is not None else "unknown",
                        file_path=abs_path,
                        source="local",
                    )
                )
        return tracks

    def prepare_track(self, track: TrackInfo) -> TrackInfo:
        if not track.file_path or not os.path.isfile(track.file_path):
            raise FileNotFoundError(t("error.audio_not_found", path=track.file_path))
        return track
