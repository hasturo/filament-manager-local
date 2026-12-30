# Filament Manager lokal

Diese Anleitung ist fuer Anwender. Das Programm laeuft auf dem eigenen Rechner und oeffnet eine lokale Seite im Browser. Es zeigt und bearbeitet die Filament-Manager-Daten von Bambu Studio sowie die Benutzer-Presets und deren Bambu-Lab-Drucker.

Python muss fuer die fertigen Downloads nicht installiert sein.

## Voraussetzungen

- Bambu Studio ist installiert.
- In Bambu Studio wurde mindestens einmal angemeldet.
- Vor Aenderungen an Cloud-Daten oder Presets muss Bambu Studio geschlossen sein. Sonst kann Studio die Dateien wieder ueberschreiben.

## Download und Start

Die fertigen Dateien liegen unter **Releases** auf GitHub.

### Windows

1. `FilamentManager.exe` herunterladen.
2. Die Datei per Doppelklick starten.
3. Der Browser oeffnet `http://127.0.0.1:8765/`.

Zum Beenden das Konsolenfenster schliessen.

### macOS

Das Mac-Aequivalent zur Windows-`.exe` ist die `FilamentManager.app` in einer `.dmg`.

1. Die passende DMG herunterladen und oeffnen.
2. `FilamentManager.app` nach **Programme** ziehen.
3. Beim ersten Start die App mit Rechtsklick oeffnen und **Oeffnen** bestaetigen.
4. Der Browser oeffnet das lokale Interface.

- Intel-Mac: `FilamentManager-macos-intel.dmg`
- Apple Silicon (M1, M2, M3, M4): `FilamentManager-macos-arm64.dmg`, falls die Datei im Release liegt. Sonst die Intel-DMG verwenden. macOS kann dann Rosetta installieren.

macOS warnt beim ersten Start, weil die App nicht mit einem Apple-Entwicklerzertifikat signiert ist. Zum Beenden die App im Dock schliessen.

Wenn das Programm schon laeuft und erneut gestartet wird, oeffnet sich nur der Browser auf die bereits laufende Seite.

## Hauptseite: Spulen

![Hauptseite mit Spulenliste und Editor](docs/bilder/hauptseite.png)

Oben stehen die Anzahl der Spulen, die Anzahl der Presets, der Hinweis **lokale filamentdb**, der aktuell in Bambu Studio gewaehlte Drucker und ob Bambu Studio gerade laeuft. Wenn die lokale Datenbank erkannt wurde, ist **lokale filamentdb** gruen hinterlegt.

### Schaltflaechen oben

- **Spulen**: zeigt die Filament-Manager-Spulen.
- **Presets und Drucker**: zeigt die Benutzer-Presets und die zugeordneten Drucker.
- **Lokal neu laden**: liest die lokale Datenbank erneut ein. Es wird nichts in die Cloud geschrieben.
- **Aus Cloud holen**: uebernimmt die Spulen aus dem Bambu-Konto in die lokale Datenbank. Bambu Studio muss dafuer geschlossen sein.
- **Neue Spule**: oeffnet rechts ein leeres Formular.

### Spulenliste

Jede Zeile ist eine Spule aus dem Filament Manager.

- Farbpunkt: Farbe der Spule
- Hersteller, Name, Typ
- Filament-ID: verbindet die Spule mit einem Preset. Ohne diese ID kann das AMS die Spule oft nicht verwenden.
- Drucker: Bambu-Lab-Drucker der zugehoerigen Presets. Der aktuelle Drucker ist gruen, andere Bambu-Drucker sind gelb.
- Preset:
  - **aktueller Drucker**: ein passendes Preset fuer den aktuellen Drucker ist vorhanden
  - **anderer Drucker**: ein Preset ist vorhanden, aber nicht fuer den aktuellen Drucker
  - **Preset fehlt**: zur Filament-ID gibt es kein lokales Benutzerpreset
  - **keine ID**: die Spule hat keine Filament-ID

Ein Klick auf eine Zeile oeffnet die Spule rechts.

### Spule bearbeiten

Rechts koennen diese Felder geaendert werden:

- Status: aktiv oder Angaben fehlen
- Hersteller
- Material
- Name
- Filament-ID
- Farbe
- aktuelles Gewicht in Gramm
- volles Gewicht in Gramm
- Notiz

Darunter stehen die zugeordneten Benutzerpresets und deren Bambu-Lab-Drucker.

- **Lokal speichern**: speichert nur in der lokalen Datenbank.
- **In Cloud schreiben**: speichert lokal und schreibt die Spule in das Bambu-Konto. Eine neue Spule wird dort angelegt. Bambu Studio muss geschlossen sein.
- **Loeschen**: entfernt die Spule lokal. Bei einer Cloud-Spule wird sie auch im Bambu-Konto geloescht. Bambu Studio muss dafuer geschlossen sein.

Die Spulen-ID bleibt unveraendert. Neue lokale Spulen bekommen zuerst eine vorlaeufige ID und nach dem Schreiben in die Cloud die ID aus dem Konto.

## Presets und Drucker

![Preset suchen und Drucker speichern](docs/bilder/presets-drucker.png)

![Ausgewaehltes Preset mit gesetztem Drucker](docs/bilder/presets-drucker-x1c.png)

Auf dieser Seite stehen die Benutzer-Presets aus Bambu Studio.

### Liste filtern

- **Preset suchen**: filtert nach Name, Filament-ID oder Drucker.
- **nur auffaellige**: zeigt nur Presets mit Problemen.

### Status der Presets

- **passt**: der aktuelle Drucker ist eingetragen
- **vererbt**: die Drucker kommen vom uebergeordneten Systempreset
- **aktueller Drucker fehlt**: das Preset wirkt fuer den aktuellen Drucker gedacht, der Drucker fehlt aber
- **anderer Bambu-Drucker**: es sind Bambu-Drucker eingetragen, aber nicht der aktuelle
- **kein Bambu-Drucker**: es ist kein Bambu-Lab-Drucker eingetragen
- **fremder Drucker**: es sind Drucker anderer Hersteller eingetragen, zum Beispiel Creality oder Prusa

### Drucker aendern

1. Ein Preset in der Liste anklicken.
2. Rechts die Bambu-Lab-Drucker anhaken oder abwaehlen.
3. Optional **Nur aktueller Drucker** waehlen. Dann bleibt nur der Drucker aktiv, der gerade in Bambu Studio eingestellt ist.
4. **Drucker speichern** klicken.

Bambu Studio muss geschlossen sein. Das Speichern aendert das lokale Preset und die Cloud-Kopie. Die Cloud-Aenderung legt das Preset neu an und entfernt die alte Cloud-Kopie.

Unter dem Presetnamen stehen die Quelle der Druckerangabe, der aktuelle Drucker und gegebenenfalls das vererbte Systempreset. Fremde Drucker erscheinen als rote Hinweise.

## Was lokal bleibt und was in die Cloud geht

- Die lokale Datei ist eine Arbeitskopie des Filament Managers.
- **Lokal speichern** aendert nur diese Kopie.
- **Aus Cloud holen** und **In Cloud schreiben** sprechen mit dem Bambu-Konto.
- Preset-Aenderungen an den Druckern werden lokal und in der Cloud gespeichert.
- Es gibt keinen automatischen Hintergrund-Sync. Cloud-Aktionen starten nur ueber die Schaltflaechen.

## Typische Meldungen

- **Bambu Studio laeuft**: Studio schliessen und die Aktion erneut ausfuehren.
- **Bambu-Studio-Benutzerordner wurde nicht gefunden**: Bambu Studio einmal starten und anmelden.
- **Lokale Datenbank geladen**: die Seite hat die lokalen Daten gelesen.
- Startfehler erscheinen unter Windows als Meldung und auf dem Mac als Hinweisdialog.

## Beenden

- Windows: Konsolenfenster schliessen.
- macOS: App im Dock beenden.
- Danach ist die lokale Seite nicht mehr erreichbar.
