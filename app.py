# -*- coding: utf-8 -*-
"""Lokales Webinterface fuer die Bambu Studio Filament-Manager-Datenbank."""

from __future__ import annotations

import json
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from bambu_local import (
    INVENTORY_FILE,
    create_cloud_spool,
    current_printer,
    delete_cloud_spools,
    list_bambu_printers,
    list_user_presets,
    load_token,
    local_preset_index,
    read_local_inventory,
    refresh_inventory_from_cloud,
    refresh_paths,
    studio_running,
    update_cloud_spool,
    update_user_preset_printers,
    write_local_inventory,
)

HOST = "127.0.0.1"
PORT = 8765
LOCK = threading.Lock()

PAGE = r"""<!DOCTYPE html>
<html lang="de">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Filament Manager lokal</title>
  <style>
    :root {
      --bg: #10141c;
      --panel: #1a2130;
      --line: #2c3648;
      --text: #e8eef8;
      --muted: #93a0b5;
      --accent: #3d8bfd;
      --ok: #3ecf8e;
      --warn: #f0b429;
      --bad: #ef6b6b;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--text);
    }
    header, main { padding: 20px 24px; }
    header {
      border-bottom: 1px solid var(--line);
      display: flex;
      justify-content: space-between;
      gap: 16px;
      align-items: flex-start;
      flex-wrap: wrap;
    }
    h1 { margin: 0 0 6px; font-size: 22px; }
    .muted { color: var(--muted); font-size: 13px; }
    .toolbar { display: flex; gap: 8px; flex-wrap: wrap; }
    button, input, select, textarea {
      font: inherit;
      color: var(--text);
      background: #121826;
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 8px 10px;
    }
    button { cursor: pointer; background: #223049; }
    button.primary { background: var(--accent); border-color: var(--accent); color: white; }
    button.danger { background: #5a2424; border-color: #7a3030; }
    button.active { outline: 2px solid var(--accent); }
    .status {
      margin: 16px 24px 0;
      padding: 10px 12px;
      border-radius: 8px;
      background: #182131;
      border: 1px solid var(--line);
    }
    .status.ok { border-color: #245c43; }
    .status.bad { border-color: #7a3030; }
    .db-found {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      background: #1d3d30;
      color: var(--ok);
    }
    .db-missing {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      background: #3d1d1d;
      color: var(--bad);
    }
    table { width: 100%; border-collapse: collapse; }
    th, td { padding: 10px 8px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; }
    th { color: var(--muted); font-weight: 600; font-size: 12px; text-transform: uppercase; }
    .chip {
      width: 18px; height: 18px; border-radius: 50%;
      border: 1px solid #ffffff55; display: inline-block; vertical-align: middle;
    }
    .badge { font-size: 12px; padding: 3px 8px; border-radius: 999px; display: inline-block; margin: 0 4px 4px 0; }
    .badge.ok { background: #1d3d30; color: var(--ok); }
    .badge.warn { background: #3d3216; color: var(--warn); }
    .badge.bad { background: #3d1d1d; color: var(--bad); }
    .layout { display: grid; grid-template-columns: 1.6fr 1fr; gap: 18px; }
    .card { background: var(--panel); border: 1px solid var(--line); border-radius: 12px; padding: 16px; }
    .form { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
    .form label { display: flex; flex-direction: column; gap: 4px; font-size: 13px; color: var(--muted); }
    .form .full { grid-column: 1 / -1; }
    tr.selected { background: #223049; }
    .hidden { display: none; }
    .printers { display: flex; flex-wrap: wrap; gap: 6px; }
    .printer-group { margin-bottom: 12px; }
    .printer-group h3 { margin: 0 0 6px; font-size: 13px; color: var(--muted); }
    .check { display: flex; gap: 8px; align-items: center; margin: 4px 0; font-size: 13px; }
    .scroll { max-height: 62vh; overflow: auto; }
    @media (max-width: 980px) { .layout { grid-template-columns: 1fr; } }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>Filament Manager lokal</h1>
      <div class="muted" id="meta">Lade lokale Datenbank...</div>
    </div>
    <div class="toolbar">
      <button id="tabSpools" class="active">Spulen</button>
      <button id="tabPresets">Presets und Drucker</button>
      <button id="btnReload">Lokal neu laden</button>
      <button id="btnPull">Aus Cloud holen</button>
      <button class="primary" id="btnNew">Neue Spule</button>
    </div>
  </header>
  <div id="status" class="status">Bereit.</div>
  <main id="spoolView" class="layout">
    <section class="card">
      <table>
        <thead>
          <tr>
            <th></th>
            <th>Hersteller</th>
            <th>Name</th>
            <th>Typ</th>
            <th>Filament-ID</th>
            <th>Drucker</th>
            <th>Preset</th>
          </tr>
        </thead>
        <tbody id="rows"></tbody>
      </table>
    </section>
    <section class="card">
      <h2 id="formTitle" style="margin-top:0">Spule bearbeiten</h2>
      <form id="form" class="form">
        <label>Spulen-ID<input name="spool_id" readonly></label>
        <label>Status
          <select name="status">
            <option value="active">aktiv</option>
            <option value="info_needed">Angaben fehlen</option>
          </select>
        </label>
        <label>Hersteller<input name="brand"></label>
        <label>Material<input name="material_type"></label>
        <label class="full">Name<input name="series"></label>
        <label>Filament-ID<input name="setting_id"></label>
        <label>Farbe<input name="color_code" type="color"></label>
        <label>Aktuelles Gewicht (g)<input name="net_weight" type="number" min="0" step="1"></label>
        <label>Volles Gewicht (g)<input name="initial_weight" type="number" min="0" step="1"></label>
        <label class="full">Notiz<textarea name="note" rows="3"></textarea></label>
        <div class="full">
          <div class="muted">Zugeordnete Presets und Bambu-Lab-Drucker</div>
          <div id="spoolPresets" class="printers"></div>
        </div>
        <div class="full toolbar">
          <button class="primary" type="submit">Lokal speichern</button>
          <button type="button" id="btnPush">In Cloud schreiben</button>
          <button class="danger" type="button" id="btnDelete">Loeschen</button>
        </div>
      </form>
    </section>
  </main>
  <main id="presetView" class="layout hidden">
    <section class="card">
      <div class="toolbar" style="margin-bottom:12px">
        <input id="presetFilter" placeholder="Preset suchen" style="flex:1">
        <label class="check"><input type="checkbox" id="onlyProblems"> nur auffaellige</label>
      </div>
      <div class="scroll">
        <table>
          <thead>
            <tr>
              <th>Preset</th>
              <th>Filament-ID</th>
              <th>Bambu-Lab-Drucker</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody id="presetRows"></tbody>
        </table>
      </div>
    </section>
    <section class="card">
      <h2 id="presetTitle" style="margin-top:0">Preset waehlen</h2>
      <div class="muted" id="presetMeta"></div>
      <div id="otherPrinters" class="printers" style="margin:10px 0"></div>
      <div id="printerChecks" class="scroll"></div>
      <div class="toolbar" style="margin-top:12px">
        <button class="primary" id="btnSavePrinters">Drucker speichern</button>
        <button id="btnCurrentOnly">Nur aktueller Drucker</button>
      </div>
    </section>
  </main>
  <script>
    const state = {
      spools: [],
      selected: null,
      presets: {},
      userPresets: [],
      selectedPreset: null,
      printers: [],
      currentPrinter: "",
      tab: "spools"
    };
    const statusEl = document.getElementById("status");
    const rowsEl = document.getElementById("rows");
    const form = document.getElementById("form");
    const metaEl = document.getElementById("meta");

    function setStatus(text, kind) {
      statusEl.textContent = text;
      statusEl.className = "status" + (kind ? " " + kind : "");
    }

    function colorValue(code) {
      const raw = (code || "#ffffff").replace("#", "");
      return "#" + raw.slice(0, 6);
    }

    function matchingPresets(spool) {
      return state.presets[spool.setting_id] || [];
    }

    function spoolPrinters(spool) {
      const names = [];
      matchingPresets(spool).forEach(item => {
        (item.compatible_printers || []).forEach(printer => {
          if (printer.startsWith("Bambu Lab ") && !names.includes(printer)) names.push(printer);
        });
      });
      return names;
    }

    function presetBadge(spool) {
      if (!spool.setting_id) return '<span class="badge bad">keine ID</span>';
      const matches = matchingPresets(spool);
      if (!matches.length) return '<span class="badge bad">Preset fehlt</span>';
      if (matches.some(item => item.x1c_04)) return '<span class="badge ok">aktueller Drucker</span>';
      return '<span class="badge warn">anderer Drucker</span>';
    }

    function printerBadges(printers) {
      if (!printers.length) return '<span class="badge bad">keine Angabe</span>';
      return printers.map(printer => {
        const current = printer === state.currentPrinter ? "ok" : "warn";
        return `<span class="badge ${current}">${printer}</span>`;
      }).join("");
    }

    function render() {
      rowsEl.innerHTML = state.spools.map(spool => {
        const selected = state.selected && state.selected.spool_id === spool.spool_id ? "selected" : "";
        return `<tr class="${selected}" data-id="${spool.spool_id}">
          <td><span class="chip" style="background:${colorValue(spool.color_code)}"></span></td>
          <td>${spool.brand || "-"}</td>
          <td>${spool.series || "-"}</td>
          <td>${spool.material_type || "-"}</td>
          <td>${spool.setting_id || "-"}</td>
          <td>${printerBadges(spoolPrinters(spool))}</td>
          <td>${presetBadge(spool)}</td>
        </tr>`;
      }).join("");
      rowsEl.querySelectorAll("tr").forEach(row => {
        row.addEventListener("click", () => selectSpool(row.dataset.id));
      });
      renderPresets();
    }

    function renderSpoolPresets(spool) {
      const box = document.getElementById("spoolPresets");
      const matches = matchingPresets(spool).filter(item => (item.compatible_printers || []).length);
      if (!matches.length) {
        box.innerHTML = '<span class="badge bad">kein Benutzerpreset</span>';
        return;
      }
      box.innerHTML = matches.map(item => {
        const printers = (item.compatible_printers || []).filter(name => name.startsWith("Bambu Lab "));
        return `<div style="width:100%"><strong>${item.name}</strong><div>${printerBadges(printers)}</div></div>`;
      }).join("");
    }

    function fillForm(spool) {
      form.spool_id.value = spool.spool_id || "";
      form.status.value = spool.status || "active";
      form.brand.value = spool.brand || "";
      form.material_type.value = spool.material_type || "";
      form.series.value = spool.series || "";
      form.setting_id.value = spool.setting_id || "";
      form.color_code.value = colorValue(spool.color_code);
      form.net_weight.value = spool.net_weight || 0;
      form.initial_weight.value = spool.initial_weight || 0;
      form.note.value = spool.note || "";
      document.getElementById("formTitle").textContent = spool.spool_id ? "Spule bearbeiten" : "Neue Spule";
      renderSpoolPresets(spool);
    }

    function selectSpool(id) {
      state.selected = state.spools.find(item => item.spool_id === id) || null;
      if (state.selected) fillForm(state.selected);
      render();
    }

    function formSpool() {
      const current = state.selected || {};
      const color = form.color_code.value + "FF";
      return {
        ...current,
        spool_id: form.spool_id.value,
        status: form.status.value,
        brand: form.brand.value.trim(),
        material_type: form.material_type.value.trim(),
        series: form.series.value.trim(),
        setting_id: form.setting_id.value.trim(),
        color_code: color,
        net_weight: Number(form.net_weight.value || 0),
        initial_weight: Number(form.initial_weight.value || 0),
        note: form.note.value,
        remain_percent: Number(form.initial_weight.value) > 0
          ? Math.round(Number(form.net_weight.value || 0) / Number(form.initial_weight.value) * 100)
          : 100
      };
    }

    function presetLooksCurrent(preset) {
      return (preset.name || "").includes(state.currentPrinter) || !(preset.name || "").includes(" nozzle");
    }

    function presetStatus(preset) {
      if (preset.other_printers && preset.other_printers.length) return '<span class="badge bad">fremder Drucker</span>';
      if (!preset.bambu_printers.length) return '<span class="badge bad">kein Bambu-Drucker</span>';
      if (!preset.current_printer_ok && presetLooksCurrent(preset)) return '<span class="badge warn">aktueller Drucker fehlt</span>';
      if (!preset.current_printer_ok) return '<span class="badge warn">anderer Bambu-Drucker</span>';
      if (preset.printer_source && preset.printer_source.startsWith("vererbt")) return '<span class="badge warn">vererbt</span>';
      return '<span class="badge ok">passt</span>';
    }

    function renderPresets() {
      const filter = (document.getElementById("presetFilter").value || "").toLowerCase();
      const onlyProblems = document.getElementById("onlyProblems").checked;
      const rows = state.userPresets.filter(preset => {
        const hay = `${preset.name} ${preset.filament_id} ${(preset.bambu_printers || []).join(" ")}`.toLowerCase();
        if (filter && !hay.includes(filter)) return false;
        if (!onlyProblems) return true;
        return (preset.other_printers || []).length || !(preset.bambu_printers || []).length || (!preset.current_printer_ok && presetLooksCurrent(preset));
      });
      document.getElementById("presetRows").innerHTML = rows.map(preset => {
        const selected = state.selectedPreset && state.selectedPreset.path === preset.path ? "selected" : "";
        return `<tr class="${selected}" data-path="${preset.path}">
          <td>${preset.name}</td>
          <td>${preset.filament_id || "-"}</td>
          <td>${printerBadges(preset.bambu_printers || [])}</td>
          <td>${presetStatus(preset)}</td>
        </tr>`;
      }).join("");
      document.querySelectorAll("#presetRows tr").forEach(row => {
        row.addEventListener("click", () => selectPreset(row.dataset.path));
      });
    }

    function groupedPrinters() {
      const groups = {};
      state.printers.forEach(printer => {
        const model = printer.replace(/ 0\.[0-9] nozzle.*$/, "");
        if (!groups[model]) groups[model] = [];
        groups[model].push(printer);
      });
      return groups;
    }

    function selectPreset(path) {
      state.selectedPreset = state.userPresets.find(item => item.path === path) || null;
      const preset = state.selectedPreset;
      if (!preset) return;
      document.getElementById("presetTitle").textContent = preset.name;
      document.getElementById("presetMeta").textContent =
        `Quelle: ${preset.printer_source || "-"} · aktueller Drucker: ${state.currentPrinter}` +
        (preset.inherits ? ` · erbt von ${preset.inherits}` : "");
      document.getElementById("otherPrinters").innerHTML = (preset.other_printers || []).length
        ? preset.other_printers.map(name => `<span class="badge bad">${name}</span>`).join("")
        : "";
      const selected = new Set(preset.compatible_printers.length ? preset.compatible_printers : preset.bambu_printers);
      const groups = groupedPrinters();
      document.getElementById("printerChecks").innerHTML = Object.keys(groups).map(model => {
        const checks = groups[model].map(printer => {
          const checked = selected.has(printer) ? "checked" : "";
          return `<label class="check"><input type="checkbox" value="${printer}" ${checked}> ${printer}</label>`;
        }).join("");
        return `<div class="printer-group"><h3>${model}</h3>${checks}</div>`;
      }).join("");
      renderPresets();
    }

    function selectedPrinterValues() {
      return [...document.querySelectorAll("#printerChecks input:checked")].map(item => item.value);
    }

    async function api(path, options) {
      const response = await fetch(path, options);
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Anfrage fehlgeschlagen");
      return data;
    }

    async function loadLocal() {
      const data = await api("/api/inventory");
      state.spools = data.spools || [];
      state.presets = data.presets || {};
      state.userPresets = data.user_presets || [];
      state.printers = data.bambu_printers || [];
      state.currentPrinter = data.printer || "";
      const dbLabel = data.inventory_found
        ? '<span class="db-found">lokale filamentdb</span>'
        : '<span class="db-missing">lokale filamentdb nicht gefunden</span>';
      metaEl.innerHTML = `${state.spools.length} Spulen · ${state.userPresets.length} Presets · ${dbLabel} · Drucker ${data.printer}` +
        (data.studio_running ? " · Bambu Studio laeuft" : " · Bambu Studio geschlossen");
      if (state.selected) {
        state.selected = state.spools.find(item => item.spool_id === state.selected.spool_id) || state.spools[0] || null;
      } else {
        state.selected = state.spools[0] || null;
      }
      if (state.selected) fillForm(state.selected);
      if (state.selectedPreset) {
        const again = state.userPresets.find(item => item.path === state.selectedPreset.path);
        if (again) selectPreset(again.path);
      }
      render();
    }

    function showTab(tab) {
      state.tab = tab;
      document.getElementById("spoolView").classList.toggle("hidden", tab !== "spools");
      document.getElementById("presetView").classList.toggle("hidden", tab !== "presets");
      document.getElementById("tabSpools").classList.toggle("active", tab === "spools");
      document.getElementById("tabPresets").classList.toggle("active", tab === "presets");
      document.getElementById("btnNew").classList.toggle("hidden", tab !== "spools");
    }

    document.getElementById("tabSpools").onclick = () => showTab("spools");
    document.getElementById("tabPresets").onclick = () => showTab("presets");
    document.getElementById("presetFilter").oninput = renderPresets;
    document.getElementById("onlyProblems").onchange = renderPresets;
    document.getElementById("btnReload").onclick = async () => {
      try {
        await loadLocal();
        setStatus("Lokale Datenbank neu geladen.", "ok");
      } catch (err) { setStatus(err.message, "bad"); }
    };
    document.getElementById("btnPull").onclick = async () => {
      try {
        const data = await api("/api/pull", { method: "POST" });
        await loadLocal();
        setStatus(data.message, "ok");
      } catch (err) { setStatus(err.message, "bad"); }
    };
    document.getElementById("btnNew").onclick = () => {
      state.selected = {
        spool_id: "",
        brand: "",
        material_type: "PLA",
        series: "",
        setting_id: "",
        color_code: "#FFFFFFFF",
        net_weight: 1000,
        initial_weight: 1000,
        note: "",
        status: "active"
      };
      fillForm(state.selected);
      render();
    };
    form.onsubmit = async (event) => {
      event.preventDefault();
      try {
        const data = await api("/api/spool", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(formSpool())
        });
        await loadLocal();
        selectSpool(data.spool.spool_id);
        setStatus(data.message, "ok");
      } catch (err) { setStatus(err.message, "bad"); }
    };
    document.getElementById("btnPush").onclick = async () => {
      try {
        const data = await api("/api/push", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(formSpool())
        });
        await loadLocal();
        if (data.spool) selectSpool(data.spool.spool_id);
        setStatus(data.message, "ok");
      } catch (err) { setStatus(err.message, "bad"); }
    };
    document.getElementById("btnDelete").onclick = async () => {
      if (!form.spool_id.value) return;
      if (!confirm("Diese Spule wirklich loeschen?")) return;
      try {
        const data = await api("/api/delete", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ spool_id: form.spool_id.value, cloud: true })
        });
        state.selected = null;
        await loadLocal();
        setStatus(data.message, "ok");
      } catch (err) { setStatus(err.message, "bad"); }
    };
    document.getElementById("btnCurrentOnly").onclick = () => {
      document.querySelectorAll("#printerChecks input").forEach(item => {
        item.checked = item.value === state.currentPrinter;
      });
    };
    document.getElementById("btnSavePrinters").onclick = async () => {
      if (!state.selectedPreset) return;
      try {
        const data = await api("/api/preset-printers", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            path: state.selectedPreset.path,
            printers: selectedPrinterValues()
          })
        });
        await loadLocal();
        selectPreset(data.preset.path);
        setStatus(data.message, "ok");
      } catch (err) { setStatus(err.message, "bad"); }
    };

    loadLocal().then(() => setStatus("Lokale Datenbank geladen.", "ok")).catch(err => setStatus(err.message, "bad"));
  </script>
</body>
</html>
"""


def json_response(handler: BaseHTTPRequestHandler, payload, status=200):
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(raw)))
    handler.end_headers()
    handler.wfile.write(raw)


def read_json(handler: BaseHTTPRequestHandler) -> dict:
    length = int(handler.headers.get("Content-Length") or 0)
    if length <= 0:
        return {}
    return json.loads(handler.rfile.read(length).decode("utf-8"))


def inventory_payload() -> dict:
    data = read_local_inventory()
    return {
        "inventory_found": INVENTORY_FILE.exists(),
        "printer": current_printer(),
        "studio_running": studio_running(),
        "spools": data.get("spools") or [],
        "presets": local_preset_index(),
        "user_presets": list_user_presets(),
        "bambu_printers": list_bambu_printers(),
        "refreshed_at": data.get("refreshed_at"),
    }


def upsert_local(spool: dict) -> dict:
    data = read_local_inventory()
    spools = data.get("spools") or []
    spool_id = str(spool.get("spool_id") or "")
    if not spool_id:
        spool_id = "local-" + str(int(time.time() * 1000))
        spool["spool_id"] = spool_id
        spool.setdefault("created_at", str(int(time.time())))
        spool.setdefault("cloud_synced", False)
        spool.setdefault("diameter", 1.75)
        spool.setdefault("entry_method", "manual")
        spool.setdefault("favorite", False)
        spool.setdefault("colors", [])
        spool.setdefault("color_type", 2)
        spool.setdefault("spool_weight", 0.0)
        spool.setdefault("tag_uid", "")
        spool.setdefault("tray_id_name", "")
        spool.setdefault("bound_ams_id", "")
        spool.setdefault("bound_dev_id", "")
        spools.append(spool)
    else:
        found = False
        for index, current in enumerate(spools):
            if str(current.get("spool_id")) == spool_id:
                merged = dict(current)
                merged.update(spool)
                merged["updated_at"] = str(int(time.time()))
                spools[index] = merged
                spool = merged
                found = True
                break
        if not found:
            spools.append(spool)
    data["spools"] = spools
    write_local_inventory(data)
    return spool


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def do_GET(self):
        path = urlparse(self.path).path
        if path in {"/", "/index.html"}:
            raw = PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return
        if path == "/api/inventory":
            with LOCK:
                json_response(self, inventory_payload())
            return
        json_response(self, {"error": "Nicht gefunden"}, 404)

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            body = read_json(self)
            with LOCK:
                if path == "/api/pull":
                    if studio_running():
                        raise RuntimeError("Bambu Studio laeuft. Bitte zuerst schliessen, sonst wird die lokale Datei ueberschrieben.")
                    refresh_inventory_from_cloud()
                    json_response(self, {"message": "Cloud-Daten in die lokale Datenbank uebernommen."})
                    return
                if path == "/api/spool":
                    spool = upsert_local(body)
                    json_response(self, {"message": "Spule lokal gespeichert.", "spool": spool})
                    return
                if path == "/api/push":
                    if studio_running():
                        raise RuntimeError("Bambu Studio laeuft. Bitte zuerst schliessen.")
                    token = load_token()
                    spool = upsert_local(body)
                    spool_id = str(spool.get("spool_id") or "")
                    if spool_id.startswith("local-") or not spool_id:
                        created = create_cloud_spool(token, spool)
                        refresh_inventory_from_cloud(token)
                        new_id = str((created or {}).get("id") or "")
                        data = read_local_inventory()
                        match = next((item for item in data.get("spools") or [] if item.get("setting_id") == spool.get("setting_id") and item.get("series") == spool.get("series")), None)
                        json_response(self, {"message": "Spule in der Cloud angelegt.", "spool": match or spool, "cloud_id": new_id})
                        return
                    update_cloud_spool(token, spool)
                    spool["cloud_synced"] = True
                    upsert_local(spool)
                    json_response(self, {"message": "Spule in die Cloud geschrieben.", "spool": spool})
                    return
                if path == "/api/delete":
                    spool_id = str(body.get("spool_id") or "")
                    data = read_local_inventory()
                    data["spools"] = [item for item in data.get("spools") or [] if str(item.get("spool_id")) != spool_id]
                    write_local_inventory(data)
                    if body.get("cloud") and spool_id and not spool_id.startswith("local-"):
                        if studio_running():
                            raise RuntimeError("Lokal geloescht, Cloud-Loeschung braucht geschlossenes Bambu Studio.")
                        delete_cloud_spools(load_token(), [spool_id])
                    json_response(self, {"message": "Spule geloescht."})
                    return
                if path == "/api/preset-printers":
                    result = update_user_preset_printers(
                        str(body.get("path") or ""),
                        list(body.get("printers") or []),
                        True,
                    )
                    json_response(self, {"message": result.get("message"), "preset": result})
                    return
            json_response(self, {"error": "Nicht gefunden"}, 404)
        except Exception as exc:
            json_response(self, {"error": str(exc)}, 400)


def show_error(message: str) -> None:
    print(message)
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(0, message, "Filament Manager lokal", 0x10)
        except Exception:
            pass
        return
    if sys.platform == "darwin":
        try:
            import subprocess

            safe = message.replace("\\", "\\\\").replace('"', '\\"')
            subprocess.run(
                [
                    "osascript",
                    "-e",
                    'display alert "Filament Manager lokal" message "%s" as critical' % safe,
                ],
                check=False,
            )
        except Exception:
            pass


def main():
    url = "http://%s:%s/" % (HOST, PORT)
    try:
        refresh_paths()
    except Exception as exc:
        show_error(str(exc))
        raise SystemExit(1)
    if not INVENTORY_FILE.exists():
        try:
            refresh_inventory_from_cloud()
        except Exception:
            write_local_inventory({"spools": []})
    try:
        server = ThreadingHTTPServer((HOST, PORT), Handler)
    except OSError:
        webbrowser.open(url)
        return
    print("Filament Manager lokal: " + url)
    threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    server.serve_forever()


if __name__ == "__main__":
    main()
