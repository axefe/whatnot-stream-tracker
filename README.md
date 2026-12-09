# Whatnot Stream Tracker v1.1.2

Windows-Desktop-App zum lokalen Erfassen von Whatnot-Verkäufen. Der Tracker liest einen markierten Bildschirmbereich mit OCR, erkennt Verkaufsmeldungen und schreibt die Ergebnisse in eine fortlaufende CSV-Datei sowie in sitzungsbezogene Excel-Dateien.

## Fehlerkorrektur v1.1.2: XLSX pro Tracking-Sitzung

- Beim Klick auf **Start** beginnt eine neue Tracking-Sitzung und eine neue XLSX-Arbeitsmappe wird angelegt.
- Jeder erkannte Verkauf während dieser Sitzung kommt als weitere Zeile in genau diese Arbeitsmappe.
- **Stop** beendet die Sitzung. Ein erneuter Klick auf **Start** legt eine neue Datei an.
- Sitzungen am selben Tag werden fortlaufend nummeriert, zum Beispiel `09 Dezember 2026 - 001.xlsx`, `09 Dezember 2026 - 002.xlsx`.
- Die XLSX-Datei wird beim Start angelegt, auch wenn in einer Sitzung kein Verkauf erkannt wird. Vorhandene Ergebnisdateien werden nicht überschrieben.
- Die CSV bleibt wie bisher ein fortlaufender Export über alle Verkäufe und Sitzungen.

Die OCR-Laufzeitkorrektur aus v1.1.1 bleibt enthalten. Für den Build selbst wird ein ASCII-Projektpfad empfohlen, damit die native Tesseract-Prüfung nicht an Unicode-Zeichen im Quellordnerpfad scheitert.

## Für Nutzer: installieren und direkt starten

Die Windows-Buildkonfiguration erzeugt **Whatnot-Stream-Tracker-v1.1.2-Setup.exe**. Dieses Quellpaket enthält den Installer-Build, aber noch keine fertige Setup.exe; der Build muss auf Windows x64 ausgeführt werden (siehe unten).

1. Setup ausführen (standardmäßig ohne Adminrechte).
2. Im Startmenü **Whatnot Stream Tracker** öffnen; optional kann während der Installation ein Desktop-Symbol angelegt werden.
3. Im Tab **Tracken** auf **Start** klicken und den Bereich mit Artikelname/Preis markieren.
4. Die Session läuft, bis du auf **Stop** klickst. Alle Verkäufe währenddessen werden in dieselbe XLSX geschrieben.

Der Windows-Installer enthält die Programm-Laufzeit, Tesseract sowie die deutschen und englischen OCR-Sprachmodelle. Auf dem Ziel-PC muss **weder Python noch Tesseract separat installiert** sein. Nach dem Download des Installers ist für den normalen Betrieb keine Internetverbindung erforderlich. Die Erkennung und Speicherung laufen lokal auf dem PC.

## Dateien und Einstellungen

- CSV: `Dokumente\Whatnot Stream Tracker\ergebnisse.csv` (fortlaufend über alle Sitzungen)
- Eine Excel-Datei je Tracking-Sitzung: `Dokumente\Whatnot Stream Tracker\Ergebnisse\`
- Dateiname: deutsches Startdatum der Sitzung plus Tagesnummer, z. B. `09 Dezember 2026 - 001.xlsx`
- Einstellungen: `%APPDATA%\Whatnot Stream Tracker\config.json`
- Protokoll: `%LOCALAPPDATA%\Whatnot Stream Tracker\tracker.log`

Der Ausgabeordner lässt sich im Tab **Einstellungen** ändern. Bereits vorhandene Ergebnisdateien werden nicht überschrieben; die nächste Sitzung erhält die nächste freie Nummer für den jeweiligen Tag. Eine alte `config.json` aus v1.0.0 wird beim ersten Start in den Benutzerordner übernommen und ihre bisherigen Ausgabeziele bleiben erhalten.

## Erkennungsqualität

Die Erkennung nutzt den sichtbaren Text im ausgewählten Bildbereich. Halte den Artikel und die Whatnot-Verkaufsmeldung im markierten Ausschnitt sichtbar. OCR kann sich verlesen; kontrolliere Preise und Titel stichprobenartig. Es werden nur Verkaufsmeldungen verarbeitet, die die vorhandenen Bestätigungs- und Duplikatregeln erfüllen.

## Tests

Mit Python und den in `requirements.txt` angegebenen Desktop-Bibliotheken:

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Die Tests prüfen Parser, Duplikaterkennung, CSV/XLSX-Ausgabe mit mehreren Verkäufen je Sitzung, Nummerierung mehrerer Sitzungen sowie UI-Start/Navigation/Einstellungen und einen simulierten Erfassungs-zu-Export-Durchlauf. Für einen Quellstart wird zusätzlich Tesseract OCR mit `deu`- und `eng`-Sprachdaten benötigt. Der fertige Installer bringt diese Laufzeit mit.

## Windows-Setup bauen

Der Build benötigt Windows x64, Internetzugriff und Inno Setup 6 oder 7. Das Skript richtet eine isolierte Build-Umgebung ein, lädt fehlendes Python 3.14.11 mit SHA-256-Prüfung, installiert vollständig gehashte Build-Abhängigkeiten, testet die Anwendung und erstellt eine eigenständige Setup-Datei:

```powershell
.\installer\build_desktop.ps1
```

Für diesen Build ist ein einfacher ASCII-Pfad wie `C:\WST112` empfohlen, damit Tesseract in der Build-Validierung nicht an Unicode-Zeichen im Quellpfad scheitert.

Ausgabe: `dist\Whatnot-Stream-Tracker-v1.1.2-Setup.exe`.
