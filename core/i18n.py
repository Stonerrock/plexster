import ctypes
import locale
import os
import sys
import threading

from core.locales import de as _de
from core.locales import en as _en

SUPPORTED_LANGUAGES = ("de", "en")
DEFAULT_FALLBACK_LANGUAGE = "en"

_CATALOGS = {
    "de": _de.STRINGS,
    "en": _en.STRINGS,
}

_LOCK = threading.Lock()


def parse_language_code(raw: str) -> str:
    """Normalisiert einen Locale-/Sprachcode auf 'de' oder 'en'."""
    value = (raw or "").strip().lower()
    if value.startswith("de") or value.startswith("german"):
        return "de"
    return "en"


def detect_system_language() -> str:
    """Erkennt die Systemsprache (Deutsch bei de_*, sonst Englisch)."""
    candidates = []

    try:
        loc_name = locale.getlocale()[0]
        if loc_name:
            candidates.append(loc_name)
    except Exception:
        pass

    for env_key in ("LC_ALL", "LC_MESSAGES", "LANG"):
        val = os.environ.get(env_key, "").strip()
        if val:
            candidates.append(val)

    for candidate in candidates:
        low = candidate.lower()
        if low.startswith("de") or low.startswith("german"):
            return "de"
        if low not in ("c", "posix"):
            return DEFAULT_FALLBACK_LANGUAGE

    # Windows-Fallback über UI-Sprach-ID (0x07 = LANG_GERMAN), nur wenn keine Locale gesetzt ist
    if sys.platform == "win32":
        try:
            lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            if (lang_id & 0xFF) == 0x07:
                return "de"
        except Exception:
            pass

    return DEFAULT_FALLBACK_LANGUAGE


_CURRENT_LANGUAGE = detect_system_language()


def get_language() -> str:
    with _LOCK:
        return _CURRENT_LANGUAGE


def set_language(lang: str) -> str:
    """Setzt die aktive Sprache ('de' oder 'en') und gibt den effektiven Code zurück."""
    global _CURRENT_LANGUAGE
    normalized = (lang or "").strip().lower()
    if normalized not in SUPPORTED_LANGUAGES:
        normalized = detect_system_language()
    with _LOCK:
        _CURRENT_LANGUAGE = normalized
    return normalized


def t(key: str, **kwargs) -> str:
    """Liefert den übersetzten Text für `key` in der aktiven Sprache."""
    with _LOCK:
        lang = _CURRENT_LANGUAGE
    text = _CATALOGS.get(lang, _en.STRINGS).get(key)
    if text is None:
        text = _en.STRINGS.get(key, key)
    if kwargs:
        try:
            return text.format(**kwargs)
        except Exception:
            return text
    return text
