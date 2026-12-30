# Filament Manager lokal

Lokales Werkzeug fuer Bambu Studio. Es zeigt die Filament-Manager-Datenbank und die Benutzer-Presets, inklusive der hinterlegten Bambu-Lab-Drucker.

Die vollstaendige Anleitung fuer Anwender steht in [ANLEITUNG.md](ANLEITUNG.md).

## Download

Auf GitHub **Releases** oeffnen und die passende Datei laden:

- Windows: `FilamentManager.exe`
- Mac mit Intel-Prozessor: `FilamentManager-macos-intel.dmg`
- Mac mit Apple Silicon (M1, M2, M3, M4): `FilamentManager-macos-arm64.dmg`, falls vorhanden. Sonst `FilamentManager-macos-intel.dmg`. macOS kann dann Rosetta installieren.

Python muss dafuer nicht installiert sein.

### Windows

1. `FilamentManager.exe` herunterladen
2. Datei per Doppelklick starten
3. Der Browser oeffnet das lokale Interface

### macOS

Das macOS-Aequivalent zur Windows-`.exe` ist die **`.app`**. Sie liegt in der `.dmg`.

1. Die passende `.dmg` herunterladen und oeffnen
2. `FilamentManager.app` nach **Programme** ziehen
3. Beim ersten Start die App mit Rechtsklick oeffnen und **Oeffnen** bestaetigen
4. Der Browser oeffnet das lokale Interface

macOS warnt beim ersten Start, weil die App nicht mit einem Apple-Entwicklerzertifikat signiert ist. Zum Beenden die App im Dock schliessen.

## Source Code

Der Quellcode liegt in diesem Repository. Zum lokalen Start aus dem Source:

```bash
pip install -r requirements.txt
python app.py
```

## Voraussetzungen

- Bambu Studio ist installiert
- In Bambu Studio einmal anmelden
- Vor dem Speichern von Cloud- oder Preset-Aenderungen Bambu Studio schliessen

## Release erzeugen

Ein Git-Tag im Format `v1.1.2` startet die Pipeline. Sie baut die Windows-EXE und die macOS-DMGs und haengt sie an das GitHub-Release. Die Intel-DMG ist Pflicht. Die Apple-Silicon-DMG wird angehaengt, sobald der passende GitHub-Runner verfuegbar ist.
