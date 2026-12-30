# -*- coding: utf-8 -*-
"""Sprachdateien fuer das lokale Filament-Manager-Interface."""

from __future__ import annotations

import json
import sys
from pathlib import Path

DEFAULT_LANG = "de"


class LocalizedError(RuntimeError):
    """Fehler mit Uebersetzungsschluessel fuer die sichtbare UI."""

    def __init__(self, key: str, **params):
        self.key = key
        self.params = {name: "" if value is None else str(value) for name, value in params.items()}
        super().__init__(key)


def resource_root() -> Path:
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def locales_dir() -> Path:
    return resource_root() / "locales"


def _read_locale_file(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Ungueltige Sprachdatei: " + path.name)
    return data


def _locale_code(path: Path, data: dict) -> str:
    meta = data.get("meta") if isinstance(data.get("meta"), dict) else {}
    code = str(meta.get("code") or path.stem).strip().lower()
    return code or path.stem.lower()


def _locale_strings(data: dict) -> dict:
    strings = data.get("strings")
    if isinstance(strings, dict):
        return {str(key): "" if value is None else str(value) for key, value in strings.items()}
    return {
        str(key): "" if value is None else str(value)
        for key, value in data.items()
        if key != "meta" and not isinstance(value, (dict, list))
    }


def iter_locale_files() -> list[Path]:
    folder = locales_dir()
    if not folder.is_dir():
        return []
    return sorted(path for path in folder.glob("*.json") if path.is_file())


def list_languages() -> list[dict]:
    languages = []
    seen = set()
    for path in iter_locale_files():
        try:
            data = _read_locale_file(path)
        except (OSError, ValueError, json.JSONDecodeError):
            continue
        code = _locale_code(path, data)
        if not code or code in seen:
            continue
        seen.add(code)
        meta = data.get("meta") if isinstance(data.get("meta"), dict) else {}
        name = str(meta.get("native_name") or meta.get("name") or code)
        languages.append({"code": code, "name": name})
    languages.sort(key=lambda item: (item["code"] != DEFAULT_LANG, item["name"].lower()))
    return languages


def load_catalogs() -> dict:
    catalogs = {}
    for path in iter_locale_files():
        try:
            data = _read_locale_file(path)
        except (OSError, ValueError, json.JSONDecodeError):
            continue
        catalogs[_locale_code(path, data)] = _locale_strings(data)
    return catalogs


def translate(key: str, lang: str | None = None, **params) -> str:
    catalogs = load_catalogs()
    fallback = catalogs.get(DEFAULT_LANG) or {}
    catalog = catalogs.get(lang or DEFAULT_LANG) or fallback
    text = catalog.get(key) or fallback.get(key) or key
    for name, value in params.items():
        text = text.replace("{" + name + "}", "" if value is None else str(value))
    return text


def format_exception(exc: BaseException, lang: str | None = None) -> str:
    if isinstance(exc, LocalizedError):
        return translate(exc.key, lang, **exc.params)
    return str(exc)


def i18n_payload() -> dict:
    languages = list_languages()
    catalogs = load_catalogs()
    codes = [item["code"] for item in languages]
    default = DEFAULT_LANG if DEFAULT_LANG in catalogs else (codes[0] if codes else DEFAULT_LANG)
    return {
        "default": default,
        "languages": languages,
        "strings": catalogs,
    }
