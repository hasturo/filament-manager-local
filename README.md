# Filament Manager lokal

Lokales Werkzeug fuer Bambu Studio. Es zeigt die Filament-Manager-Datenbank und die Benutzer-Presets, inklusive der hinterlegten Bambu-Lab-Drucker.

## Download

Fertige Windows-Version:

1. Auf GitHub **Releases** oeffnen
2. `FilamentManager.exe` herunterladen
3. Datei per Doppelklick starten
4. Der Browser oeffnet das lokale Interface

Python muss dafuer nicht installiert sein.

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

## macOS

Das macOS-Aequivalent zu einer Windows-`.exe` ist eine **`.app`**. Das ist ein Programmbuendel, das man wie ein normales Mac-Programm startet. Zusaetzlich gibt es auf dem Mac ein Unix-Binary ohne Dateiendung. Fuer die Weitergabe an Nutzer ist die `.app`, oft in einer `.dmg`, das uebliche Format.

Dieses Release liefert zuerst die Windows-EXE. Ein Mac-Build kann spaeter als `.app` ergaenzt werden.

## Release erzeugen

Ein Git-Tag im Format `v1.0.0` startet die Pipeline. Sie baut die Windows-EXE und haengt sie an das GitHub-Release.
