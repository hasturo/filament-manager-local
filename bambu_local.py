# -*- coding: utf-8 -*-
"""Lokale Hilfen fuer Bambu Studio Filament Manager und User-Presets."""

from __future__ import annotations

import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from Crypto.Cipher import AES

API_HOST = "https://api.bambulab.com"
AES_KEY = b"i4crL3LESLnWapLS"
USER_AGENT = "BBL-Slicer/v02.09.02.65"
PRINTER_04 = "Bambu Lab X1 Carbon 0.4 nozzle"


def studio_dir() -> Path:
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        if not appdata:
            raise RuntimeError("APPDATA wurde nicht gefunden.")
        return Path(appdata) / "BambuStudio"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "BambuStudio"
    return Path.home() / ".config" / "BambuStudio"


STUDIO_DIR = studio_dir()
LOGIN_CONF = STUDIO_DIR / "BambuNetworkEngine.conf"
INVENTORY_DIR = STUDIO_DIR / "filament_inventory"
INVENTORY_FILE = INVENTORY_DIR / "spools.json"


def _decrypt_login() -> dict:
    raw = LOGIN_CONF.read_bytes()
    plain = AES.new(AES_KEY, AES.MODE_ECB).decrypt(raw).rstrip(b"\x00").decode("utf-8").strip()
    return json.loads(plain)


def detect_user_id() -> str:
    try:
        user_id = str(((_decrypt_login().get("user") or {}).get("user_id")) or "")
        if user_id:
            return user_id
    except (OSError, ValueError, json.JSONDecodeError, KeyError):
        pass
    conf = STUDIO_DIR / "BambuStudio.conf"
    try:
        data = json.loads(conf.read_text(encoding="utf-8"))
        folder = str(((data.get("app") or {}).get("preset_folder")) or "")
        if folder:
            return folder
    except (OSError, json.JSONDecodeError, AttributeError):
        pass
    user_root = STUDIO_DIR / "user"
    if user_root.exists():
        folders = [path.name for path in user_root.iterdir() if path.is_dir() and path.name.isdigit()]
        if len(folders) == 1:
            return folders[0]
    raise RuntimeError("Bambu-Studio-Benutzerordner wurde nicht gefunden. Bitte einmal in Bambu Studio anmelden.")


USER_ID = ""
FILAMENT_ROOT = STUDIO_DIR / "user" / "_unset" / "filament"
FILAMENT_BASE = FILAMENT_ROOT / "base"


def refresh_paths() -> None:
    global USER_ID, FILAMENT_ROOT, FILAMENT_BASE
    USER_ID = detect_user_id()
    FILAMENT_ROOT = STUDIO_DIR / "user" / USER_ID / "filament"
    FILAMENT_BASE = FILAMENT_ROOT / "base"

STRING_KEYS = {
    "compatible_printers_condition",
    "compatible_prints_condition",
    "filament_id",
    "filament_notes",
    "from",
    "inherits",
    "name",
    "version",
    "setting_id",
    "description",
}


def studio_running() -> bool:
    try:
        import subprocess

        if sys.platform == "win32":
            result = subprocess.run(
                ["tasklist", "/FI", "IMAGENAME eq bambu-studio.exe"],
                capture_output=True,
                text=True,
                check=False,
            )
            return "bambu-studio.exe" in (result.stdout or "").lower()
        result = subprocess.run(
            ["pgrep", "-if", "BambuStudio"],
            capture_output=True,
            text=True,
            check=False,
        )
        return result.returncode == 0
    except OSError:
        return False


def load_token() -> str:
    data = _decrypt_login()
    token = ((data.get("user") or {}).get("token")) or ""
    if not token:
        raise RuntimeError("Kein lokales Bambu-Login gefunden.")
    return token


def api_request(method: str, path: str, token: str, body=None, query=None):
    url = API_HOST + path
    if query:
        url += "?" + urllib.parse.urlencode(query)
    data = None
    headers = {
        "Authorization": "Bearer " + token,
        "Accept": "application/json",
        "User-Agent": USER_AGENT,
    }
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=45) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            payload = json.loads(raw) if raw else {}
            return resp.status, payload
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            payload = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            payload = {"raw": raw[:400]}
        return exc.code, payload


def list_cloud_spools(token: str) -> list[dict]:
    items = []
    offset = 0
    limit = 50
    while True:
        status, payload = api_request(
            "GET",
            "/v1/design-user-service/my/filament/v2",
            token,
            query={"offset": offset, "limit": limit},
        )
        if status != 200:
            raise RuntimeError("Filamentliste konnte nicht geladen werden: HTTP %s" % status)
        hits = payload.get("hits") or []
        items.extend(hits)
        if len(hits) < limit:
            break
        offset += limit
        if offset > 1000:
            break
    return items


def cloud_spool_to_local(item: dict) -> dict:
    initial = float(item.get("totalNetWeight") or 0)
    net = float(item.get("netWeight") or 0)
    remain = 100
    if initial > 0:
        remain = int(max(0, min(100, round(net / initial * 100))))
    status = item.get("status")
    if status == 1 or status == "1":
        status_text = "info_needed"
    else:
        status_text = "active"
    colors = item.get("colors") or []
    if colors is None:
        colors = []
    created = item.get("createdAt") or ""
    updated = item.get("updatedAt") or ""
    return {
        "bound_ams_id": str(item.get("amsId") or ""),
        "bound_dev_id": str(item.get("devId") or ""),
        "brand": item.get("filamentVendor") or "",
        "cloud_synced": True,
        "color_code": item.get("color") or "#FFFFFFFF",
        "color_name": item.get("colorName") or "",
        "color_type": int(item.get("colorType") or 2),
        "colors": colors,
        "created_at": str(created),
        "diameter": float(item.get("diameter") or 1.75),
        "entry_method": "ams_sync" if item.get("createType") == "ams" else "manual",
        "favorite": bool(item.get("favorite") or False),
        "initial_weight": initial,
        "material_type": item.get("filamentType") or "",
        "net_weight": net,
        "note": item.get("note") or "",
        "remain_percent": remain,
        "series": item.get("filamentName") or "",
        "setting_id": item.get("filamentId") or "",
        "spool_id": str(item.get("id") or ""),
        "spool_weight": 0.0,
        "status": status_text,
        "tag_uid": item.get("RFID") or "",
        "tray_id_name": item.get("trayIdName") or "",
        "updated_at": str(updated),
    }


def local_spool_to_cloud(spool: dict, include_id: bool = True) -> dict:
    body = {
        "createType": "ams" if spool.get("entry_method") == "ams_sync" else "manual",
        "filamentVendor": spool.get("brand") or "",
        "filamentType": spool.get("material_type") or "",
        "filamentName": spool.get("series") or spool.get("material_type") or "",
        "filamentId": spool.get("setting_id") or "",
        "isSupport": False,
        "color": spool.get("color_code") or "#FFFFFFFF",
        "colorType": int(spool.get("color_type") or 2),
        "netWeight": int(round(float(spool.get("net_weight") or 0))),
        "totalNetWeight": int(round(float(spool.get("initial_weight") or 0))),
        "note": spool.get("note") or "",
        "trayIdName": spool.get("tray_id_name") or "",
    }
    colors = spool.get("colors") or []
    if colors:
        body["colors"] = colors
    if include_id and spool.get("spool_id"):
        body["id"] = int(spool["spool_id"])
    return body


def read_local_inventory() -> dict:
    if not INVENTORY_FILE.exists():
        return {"spools": []}
    return json.loads(INVENTORY_FILE.read_text(encoding="utf-8"))


def write_local_inventory(data: dict) -> None:
    INVENTORY_DIR.mkdir(parents=True, exist_ok=True)
    tmp = INVENTORY_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(INVENTORY_FILE)


def refresh_inventory_from_cloud(token: str | None = None) -> dict:
    token = token or load_token()
    spools = [cloud_spool_to_local(item) for item in list_cloud_spools(token)]
    data = {"spools": spools, "source": "cloud", "refreshed_at": int(time.time())}
    write_local_inventory(data)
    return data


def unquote_cloud(value: str) -> str:
    text = "" if value is None else str(value)
    if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
        inner = text[1:-1]
        return inner.replace("\\n", "\n").replace('\\"', '"')
    return text


def split_cloud_list(value: str) -> list[str]:
    text = "" if value is None else str(value)
    if text == "":
        return []
    if '"' in text:
        items = []
        buf = []
        in_quote = False
        escape = False
        for char in text:
            if escape:
                buf.append(char)
                escape = False
                continue
            if char == "\\" and in_quote:
                escape = True
                buf.append(char)
                continue
            if char == '"':
                in_quote = not in_quote
                continue
            if char == ";" and not in_quote:
                items.append("".join(buf).replace("\\n", "\n"))
                buf = []
                continue
            buf.append(char)
        items.append("".join(buf).replace("\\n", "\n"))
        return items
    if "," in text:
        return [part.strip() for part in text.split(",")]
    return [text]


def cloud_setting_to_local(name: str, setting: dict, version: str = "") -> dict:
    local = {}
    sample_list = False
    nozzle = str(setting.get("nozzle_temperature") or "")
    if "," in nozzle:
        sample_list = True
    for key, value in setting.items():
        if key in STRING_KEYS:
            local[key] = unquote_cloud(value) if isinstance(value, str) else value
            continue
        if isinstance(value, list):
            local[key] = value
            continue
        text = "" if value is None else str(value)
        if key in {"compatible_printers", "compatible_prints", "filament_settings_id", "filament_extruder_variant", "default_filament_colour", "filament_vendor", "filament_type", "filament_start_gcode", "filament_end_gcode"}:
            local[key] = split_cloud_list(text) if text else []
            continue
        if sample_list or "," in text or ";" in text or (text.startswith('"') and text.endswith('"')):
            local[key] = split_cloud_list(text)
        else:
            local[key] = [text]
    local["name"] = name
    local["from"] = "User"
    if version and "version" not in local:
        local["version"] = version
    if "inherits" not in local:
        local["inherits"] = ""
    if "filament_id" not in local:
        local["filament_id"] = setting.get("filament_id") or ""
    return local


def local_setting_to_cloud(local: dict) -> dict:
    setting = {}
    for key, value in local.items():
        if key in {"from", "name", "version"}:
            continue
        if isinstance(value, list):
            if key in {"compatible_printers", "compatible_prints", "filament_settings_id", "filament_extruder_variant", "filament_start_gcode", "filament_end_gcode", "default_filament_colour"}:
                setting[key] = ";".join('"%s"' % str(item).replace('"', '\\"') for item in value)
            else:
                setting[key] = ",".join(str(item) for item in value)
        else:
            setting[key] = "" if value is None else str(value)
    setting["updated_time"] = str(int(time.time()))
    return setting


def preset_paths(name: str) -> tuple[Path, Path]:
    parts = [part.strip() for part in name.split("/") if part.strip()]
    if not parts:
        raise ValueError("Presetname fehlt")
    if len(parts) == 1:
        stem = FILAMENT_BASE / parts[0]
    else:
        stem = FILAMENT_BASE.joinpath(*parts[:-1]) / parts[-1]
    return Path(str(stem) + ".json"), Path(str(stem) + ".info")


def write_info(path: Path, setting_id: str, updated_time: int | None = None, sync_info: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    stamp = int(updated_time or time.time())
    text = (
        "sync_info = %s\n"
        "user_id = %s\n"
        "setting_id = %s\n"
        "base_id = \n"
        "updated_time = %s\n"
    ) % (sync_info, USER_ID, setting_id, stamp)
    path.write_text(text, encoding="utf-8")


def write_local_preset(name: str, local_json: dict, setting_id: str, updated_time: int | None = None) -> None:
    json_path, info_path = preset_paths(name)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(local_json, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")
    write_info(info_path, setting_id, updated_time)


def list_cloud_filament_presets(token: str) -> list[dict]:
    status, payload = api_request(
        "GET",
        "/v1/iot-service/api/slicer/setting",
        token,
        query={"version": "02.09.02.65", "public": "false", "setting_type": "filament"},
    )
    if status != 200:
        raise RuntimeError("Presetliste konnte nicht geladen werden: HTTP %s" % status)
    filament = payload.get("filament") or {}
    return filament.get("private") or []


def get_cloud_preset(token: str, setting_id: str) -> dict:
    status, payload = api_request("GET", "/v1/iot-service/api/slicer/setting/" + setting_id, token)
    if status != 200:
        raise RuntimeError("Preset %s konnte nicht geladen werden: HTTP %s" % (setting_id, status))
    return payload


def create_cloud_preset(token: str, name: str, setting: dict, version: str = "2.9.0.93") -> str:
    status, payload = api_request(
        "POST",
        "/v1/iot-service/api/slicer/setting",
        token,
        body={
            "type": "filament",
            "name": name,
            "version": version,
            "base_id": "",
            "setting": setting,
        },
    )
    if status != 200 or not payload.get("setting_id"):
        raise RuntimeError("Preset %s konnte nicht angelegt werden: HTTP %s %s" % (name, status, payload.get("message") or payload.get("error")))
    return payload["setting_id"]


def delete_cloud_preset(token: str, setting_id: str) -> None:
    status, payload = api_request("DELETE", "/v1/iot-service/api/slicer/setting/" + setting_id, token)
    if status != 200:
        raise RuntimeError("Preset %s konnte nicht geloescht werden: HTTP %s %s" % (setting_id, status, payload.get("message") or payload.get("error")))


def update_cloud_spool(token: str, spool: dict) -> dict:
    status, payload = api_request(
        "PUT",
        "/v1/design-user-service/my/filament/v2",
        token,
        body=local_spool_to_cloud(spool, include_id=True),
    )
    if status != 200:
        raise RuntimeError("Spule %s konnte nicht aktualisiert werden: HTTP %s" % (spool.get("spool_id"), status))
    return payload.get("filamentV2") or payload


def create_cloud_spool(token: str, spool: dict) -> dict:
    status, payload = api_request(
        "POST",
        "/v1/design-user-service/my/filament/v2",
        token,
        body=local_spool_to_cloud(spool, include_id=False),
    )
    if status != 200:
        raise RuntimeError("Spule konnte nicht angelegt werden: HTTP %s" % status)
    return payload.get("filamentV2") or payload


def delete_cloud_spools(token: str, spool_ids: list[str]) -> None:
    status, payload = api_request(
        "DELETE",
        "/v1/design-user-service/my/filament/v2/batch",
        token,
        body={"ids": [str(item) for item in spool_ids]},
    )
    if status != 200:
        raise RuntimeError("Spulen konnten nicht geloescht werden: HTTP %s" % status)


def _add_preset(index: dict, path: Path, data: dict, system: bool = False) -> None:
    filament_id = data.get("filament_id")
    if isinstance(filament_id, list):
        filament_id = filament_id[0] if filament_id else ""
    if not filament_id or filament_id == "null":
        return
    printers = data.get("compatible_printers") or []
    if isinstance(printers, str):
        printers = [printers]
    name = data.get("name") or path.stem
    inherits = data.get("inherits") or ""
    x1c_04 = PRINTER_04 in printers or PRINTER_04 in name or (system and not printers)
    index.setdefault(str(filament_id), []).append(
        {
            "name": name,
            "path": str(path),
            "compatible_printers": printers,
            "inherits": inherits,
            "system": system,
            "x1c_04": x1c_04,
        }
    )


def local_preset_index() -> dict:
    index = {}
    catalog = load_filament_catalog()
    for item in catalog.values():
        filament_id = item.get("resolved_filament_id") or item.get("filament_id") or ""
        if not filament_id or filament_id == "null":
            continue
        printers = item.get("resolved_printers") or []
        if item.get("system") and not printers:
            continue
        index.setdefault(str(filament_id), []).append(
            {
                "name": item.get("name"),
                "path": item.get("path"),
                "compatible_printers": printers,
                "inherits": item.get("inherits") or "",
                "system": item.get("system"),
                "x1c_04": current_printer() in printers or PRINTER_04 in printers,
            }
        )
    return index


def is_bambu_printer(name: str) -> bool:
    return str(name).startswith("Bambu Lab ")


def current_printer() -> str:
    conf = STUDIO_DIR / "BambuStudio.conf"
    try:
        data = json.loads(conf.read_text(encoding="utf-8"))
        machine = ((data.get("presets") or {}).get("machine")) or ""
        if machine:
            return str(machine)
    except (OSError, json.JSONDecodeError, AttributeError):
        pass
    return PRINTER_04


def read_info_file(path: Path) -> dict:
    data = {}
    if not path.exists():
        return data
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        data[key.strip()] = value.strip()
    return data


def list_bambu_printers() -> list[str]:
    names = set()
    machine_dir = STUDIO_DIR / "system" / "BBL" / "machine"
    if machine_dir.exists():
        for path in machine_dir.glob("*.json"):
            stem = path.stem
            if "template" in stem:
                continue
            if is_bambu_printer(stem) and " nozzle" in stem:
                names.add(stem)
    user_machine = STUDIO_DIR / "user" / USER_ID / "machine"
    if user_machine.exists():
        for path in user_machine.rglob("*.json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            name = str(data.get("name") or path.stem)
            if is_bambu_printer(name) and " nozzle" in name:
                names.add(name)
    catalog = load_filament_catalog()
    for item in catalog.values():
        for printer in item.get("compatible_printers") or []:
            if is_bambu_printer(printer):
                names.add(printer)
    return sorted(names)


def _preset_record(path: Path, data: dict, system: bool) -> dict:
    printers = data.get("compatible_printers") or []
    if isinstance(printers, str):
        printers = [printers]
    filament_id = data.get("filament_id") or ""
    if isinstance(filament_id, list):
        filament_id = filament_id[0] if filament_id else ""
    return {
        "name": data.get("name") or path.stem,
        "path": str(path),
        "inherits": data.get("inherits") or "",
        "filament_id": filament_id,
        "compatible_printers": list(printers),
        "system": system,
        "from": data.get("from") or ("system" if system else "User"),
    }


def load_filament_catalog() -> dict:
    catalog = {}
    system_dir = STUDIO_DIR / "system" / "BBL" / "filament"
    if system_dir.exists():
        for path in system_dir.rglob("*.json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            record = _preset_record(path, data, True)
            catalog[record["name"]] = record
    if FILAMENT_ROOT.exists():
        for path in FILAMENT_ROOT.rglob("*.json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            record = _preset_record(path, data, False)
            info = read_info_file(path.with_suffix(".info"))
            record["setting_id"] = info.get("setting_id") or ""
            catalog[record["name"]] = record
    for record in catalog.values():
        printers, source = resolve_compatible_printers(record["name"], catalog)
        record["resolved_printers"] = printers
        record["printer_source"] = source
        record["bambu_printers"] = [item for item in printers if is_bambu_printer(item)]
        record["other_printers"] = [item for item in printers if not is_bambu_printer(item)]
        record["resolved_filament_id"] = resolve_filament_id(record["name"], catalog)
    return catalog


def resolve_filament_id(name: str, catalog: dict, seen: set | None = None) -> str:
    seen = seen or set()
    if not name or name in seen:
        return ""
    seen.add(name)
    preset = catalog.get(name)
    if not preset:
        return ""
    filament_id = preset.get("filament_id") or ""
    if filament_id and filament_id != "null":
        return str(filament_id)
    inherits = preset.get("inherits") or ""
    if inherits:
        return resolve_filament_id(inherits, catalog, seen)
    return ""


def resolve_compatible_printers(name: str, catalog: dict, seen: set | None = None) -> tuple[list[str], str]:
    seen = seen or set()
    if not name or name in seen:
        return [], "unbekannt"
    seen.add(name)
    preset = catalog.get(name)
    if not preset:
        return [], "fehlt"
    printers = preset.get("compatible_printers") or []
    if printers:
        return list(printers), "direkt"
    inherits = preset.get("inherits") or ""
    if inherits:
        resolved, _source = resolve_compatible_printers(inherits, catalog, seen)
        return resolved, "vererbt von " + inherits
    return [], "keine Angabe"


def list_user_presets() -> list[dict]:
    catalog = load_filament_catalog()
    rows = []
    current = current_printer()
    for record in catalog.values():
        if record.get("system"):
            continue
        printers = record.get("resolved_printers") or []
        bambu = record.get("bambu_printers") or []
        rows.append(
            {
                "name": record["name"],
                "path": record["path"],
                "setting_id": record.get("setting_id") or "",
                "filament_id": record.get("filament_id") or "",
                "inherits": record.get("inherits") or "",
                "compatible_printers": record.get("compatible_printers") or [],
                "resolved_printers": printers,
                "bambu_printers": bambu,
                "other_printers": record.get("other_printers") or [],
                "printer_source": record.get("printer_source") or "",
                "current_printer_ok": current in printers,
                "editable": True,
            }
        )
    rows.sort(key=lambda item: item["name"].lower())
    return rows


def update_user_preset_printers(path_str: str, printers: list[str], push_cloud: bool = True) -> dict:
    if studio_running():
        raise RuntimeError("Bambu Studio laeuft. Bitte zuerst schliessen, sonst werden Preset-Aenderungen ueberschrieben.")
    path = Path(path_str).resolve()
    root = FILAMENT_ROOT.resolve()
    if root not in path.parents and path != root:
        raise RuntimeError("Preset liegt ausserhalb des Benutzerordners.")
    if not path.exists() or path.suffix.lower() != ".json":
        raise RuntimeError("Presetdatei nicht gefunden.")
    bambu = []
    for printer in printers:
        name = str(printer).strip()
        if not name:
            continue
        if not is_bambu_printer(name):
            raise RuntimeError("Nur Bambu-Lab-Drucker sind hier erlaubt: " + name)
        if name not in bambu:
            bambu.append(name)
    if not bambu:
        raise RuntimeError("Mindestens ein Bambu-Lab-Drucker muss ausgewaehlt sein.")
    data = json.loads(path.read_text(encoding="utf-8"))
    data["compatible_printers"] = bambu
    path.write_text(json.dumps(data, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")
    info_path = path.with_suffix(".info")
    info = read_info_file(info_path)
    setting_id = info.get("setting_id") or ""
    new_setting_id = setting_id
    cloud_message = "Nur lokal gespeichert."
    if push_cloud and setting_id:
        token = load_token()
        cloud = get_cloud_preset(token, setting_id)
        setting = dict(cloud.get("setting") or {})
        setting["compatible_printers"] = ";".join('"%s"' % item for item in bambu)
        setting["updated_time"] = str(int(time.time()))
        new_setting_id = create_cloud_preset(
            token,
            cloud.get("name") or data.get("name") or path.stem,
            setting,
            cloud.get("version") or data.get("version") or "2.9.0.93",
        )
        delete_cloud_preset(token, setting_id)
        write_info(info_path, new_setting_id, int(time.time()), "")
        cloud_message = "Lokal und in der Cloud gespeichert."
    else:
        write_info(info_path, setting_id, int(time.time()), "update")
    catalog = load_filament_catalog()
    name = data.get("name") or path.stem
    record = catalog.get(name) or {}
    return {
        "name": name,
        "path": str(path),
        "setting_id": new_setting_id,
        "compatible_printers": bambu,
        "resolved_printers": record.get("resolved_printers") or bambu,
        "message": cloud_message,
    }
