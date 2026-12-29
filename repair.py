# -*- coding: utf-8 -*-
"""Einmalige Reparatur: doppelte Overture-Presets entfernen, fehlende uebertragen."""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path

import bambu_local
from bambu_local import (
    INVENTORY_FILE,
    PRINTER_04,
    cloud_setting_to_local,
    create_cloud_preset,
    create_cloud_spool,
    delete_cloud_preset,
    get_cloud_preset,
    list_cloud_filament_presets,
    list_cloud_spools,
    load_token,
    preset_paths,
    refresh_inventory_from_cloud,
    refresh_paths,
    studio_running,
    update_cloud_spool,
    write_local_preset,
)

BACKUP_DIR = Path(__file__).resolve().parent / "backup"
OLD_PRESETS = [
    {
        "setting_id": "PFUS1d4245311efa70",
        "old_names": [
            "OVERTURE ROCK PLA @BBL X1",
            "OVERTURE ROCK PLA @Bambu Lab X1 Carbon 0.4 nozzle",
        ],
        "new_name": "OVERTURE ROCK PLA @Bambu Lab X1 Carbon 0.4 nozzle",
        "filament_id": "P305f81d",
        "spool_match": ("OVERTURE", "ROCK PLA"),
    },
    {
        "setting_id": "PFUS8eb47286b9ef87",
        "old_names": [
            "OVERTURE SILK PLA Silk @BBL X1",
            "OVERTURE SILK PLA Silk @Bambu Lab X1 Carbon 0.4 nozzle",
        ],
        "new_name": "OVERTURE SILK PLA Silk @Bambu Lab X1 Carbon 0.4 nozzle",
        "filament_id": "Pe9c5a91",
        "spool_match": ("OVERTURE", "SILK PLA Silk"),
    },
]


def backup_file(path: Path) -> None:
    if not path.exists():
        return
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    target = BACKUP_DIR / path.name
    if path.is_dir():
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(path, target)
    else:
        shutil.copy2(path, target)


def delete_local_preset(name: str) -> None:
    json_path, info_path = preset_paths(name)
    for path in (json_path, info_path):
        if path.exists():
            backup_file(path)
            path.unlink()


def transfer_missing_presets(token: str) -> list[str]:
    transferred = []
    for meta in list_cloud_filament_presets(token):
        name = meta.get("name") or ""
        setting_id = meta.get("setting_id") or ""
        if not name or not setting_id:
            continue
        json_path, info_path = preset_paths(name)
        root_json = bambu_local.FILAMENT_ROOT / (name + ".json")
        if (json_path.exists() and info_path.exists()) or root_json.exists():
            continue
        payload = get_cloud_preset(token, setting_id)
        setting = payload.get("setting") or {}
        local = cloud_setting_to_local(payload.get("name") or name, setting, payload.get("version") or "")
        if payload.get("filament_id") and not local.get("filament_id"):
            local["filament_id"] = payload["filament_id"]
        write_local_preset(local["name"], local, setting_id)
        transferred.append(local["name"])
    return transferred


def recreate_overture_presets(token: str) -> dict:
    created = {}
    for item in OLD_PRESETS:
        payload = get_cloud_preset(token, item["setting_id"])
        setting = dict(payload.get("setting") or {})
        setting["filament_id"] = item["filament_id"]
        setting["compatible_printers"] = '"%s"' % PRINTER_04
        setting["filament_settings_id"] = '"%s"' % item["new_name"]
        setting["updated_time"] = str(int(time.time()))
        new_id = create_cloud_preset(
            token,
            item["new_name"],
            setting,
            payload.get("version") or "2.9.0.93",
        )
        delete_cloud_preset(token, item["setting_id"])
        for old_name in item["old_names"]:
            delete_local_preset(old_name)
        fresh = get_cloud_preset(token, new_id)
        local = cloud_setting_to_local(item["new_name"], fresh.get("setting") or setting, fresh.get("version") or "")
        local["filament_id"] = item["filament_id"]
        local["compatible_printers"] = [PRINTER_04]
        local["name"] = item["new_name"]
        write_local_preset(item["new_name"], local, new_id)
        created[item["new_name"]] = {"setting_id": new_id, "filament_id": item["filament_id"]}
    return created


def bind_manager_spools(token: str, created: dict) -> list[str]:
    changed = []
    spools = list_cloud_spools(token)
    rock = created["OVERTURE ROCK PLA @Bambu Lab X1 Carbon 0.4 nozzle"]["filament_id"]
    silk = created["OVERTURE SILK PLA Silk @Bambu Lab X1 Carbon 0.4 nozzle"]["filament_id"]
    has_tpu = False
    for item in spools:
        vendor = item.get("filamentVendor") or ""
        name = item.get("filamentName") or ""
        filament_id = item.get("filamentId") or ""
        spool = {
            "spool_id": str(item.get("id")),
            "brand": vendor,
            "material_type": item.get("filamentType") or "",
            "series": name,
            "setting_id": filament_id,
            "color_code": item.get("color") or "#FFFFFFFF",
            "color_type": item.get("colorType") or 2,
            "colors": item.get("colors") or [],
            "net_weight": item.get("netWeight") or 0,
            "initial_weight": item.get("totalNetWeight") or 0,
            "note": item.get("note") or "",
            "tray_id_name": item.get("trayIdName") or "",
            "entry_method": "ams_sync" if item.get("createType") == "ams" else "manual",
        }
        updated = False
        if vendor == "OVERTURE" and name == "ROCK PLA" and filament_id != rock:
            spool["setting_id"] = rock
            updated = True
        if vendor == "OVERTURE" and name == "SILK PLA Silk" and filament_id != silk:
            spool["setting_id"] = silk
            updated = True
        if filament_id == "Pf14b5d6":
            if vendor != "OVERTURE" or name != "PLA Matte Light Green":
                spool["brand"] = "OVERTURE"
                spool["series"] = "PLA Matte Light Green"
                spool["material_type"] = "PLA"
                updated = True
        if filament_id == "Pd3e3667" or (item.get("filamentType") == "TPU" and "TPU" in name):
            has_tpu = True
        if updated:
            update_cloud_spool(token, spool)
            changed.append("%s %s -> %s" % (spool["brand"], spool["series"], spool["setting_id"]))
    if not has_tpu:
        create_cloud_spool(
            token,
            {
                "brand": "OVERTURE",
                "material_type": "TPU",
                "series": "TPU Basic",
                "setting_id": "Pd3e3667",
                "color_code": "#000000FF",
                "color_type": 2,
                "colors": [],
                "net_weight": 1000,
                "initial_weight": 1000,
                "note": "",
                "tray_id_name": "",
                "entry_method": "manual",
            },
        )
        changed.append("OVERTURE TPU Basic angelegt")
    return changed


def main() -> None:
    refresh_paths()
    if studio_running():
        raise SystemExit("Bambu Studio laeuft noch. Bitte zuerst schliessen.")
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    if INVENTORY_FILE.exists():
        backup_file(INVENTORY_FILE)
    token = load_token()
    created = recreate_overture_presets(token)
    transferred = transfer_missing_presets(token)
    bound = bind_manager_spools(token, created)
    inventory = refresh_inventory_from_cloud(token)
    report = {
        "created_presets": created,
        "transferred_presets": transferred,
        "manager_updates": bound,
        "spool_count": len(inventory.get("spools") or []),
        "spools": [
            {
                "id": spool.get("spool_id"),
                "brand": spool.get("brand"),
                "name": spool.get("series"),
                "type": spool.get("material_type"),
                "filament_id": spool.get("setting_id"),
            }
            for spool in inventory.get("spools") or []
        ],
    }
    report_path = Path(__file__).resolve().parent / "repair_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
