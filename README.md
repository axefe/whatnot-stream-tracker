# Whatnot Stream Tracker v1.4.4

Windows-x64-App zum lokalen Erfassen von Whatnot-Verkäufen. v1.4.4 behebt die abgeschnittene Beschriftung „Einstellungen“: Alle drei Tabs sind gleich breit und werden anhand der tatsächlichen Qt-Text-/Icon-Maße dimensioniert; die Leiste bleibt exakt mittig und der Auswahlindikator folgt der Tab-Geometrie. Die runden Sonne-/Mond-Schalter sind ebenfalls vollständig sichtbar. v1.4.1 hat den öffentlichen Update-Feed aktiviert. Die Oberfläche folgt weiterhin dem UI/UX-Konzept v3; Tracking-, OCR- und Exportlogik bleiben unverändert.

## Oberfläche und Funktionen

- Drei Bereiche: **Tracken**, **Bildschirm**, **Einstellungen**.
- Dunkel- und Hell-Theme, Gold-Akzent, abgerundete Flächen und gebündelte Schrift **Nunito** (SIL Open Font License 1.1).
- Die Kopfzeile bleibt links bewusst frei; die Navigation ist exakt zentriert. Der Sonne/Mond-Schalter ist im Header und unter Darstellung in den Einstellungen icon-only und ohne sichtbare Beschriftung.
- Die v3-Navigation hat Symbol-Tabs mit gleitender Fläche; Seitenwechsel und Statushinweise blenden kurz ein. „Bewegung reduzieren“ schaltet die Übergänge ab.
- Tracken: Status, Auswahlstatus, Sitzungsdauer (steht in Pause still), Anzahl gespeicherter Verkäufe, zuletzt gespeicherter Verkauf mit Preis/Sicherheit.
- Bildschirm: Live-Vorschau, Bereichsauswahl mit Maßanzeige, Eckgriffen, Esc/Enter und Bestätigung.
- Einstellungen: Ausgabeordner, Prüfintervall (0,25–10 s, Standard 1 s), Theme, „Bewegung reduzieren“ und **Nach Updates suchen**.
- Der Ausgabeordner bestimmt XLSX- und CSV-Ziel gemeinsam. Die Fußzeile öffnet den Ausgabeordner.

## In-App-Updates

- Die App prüft beim Start nach einer kurzen Verzögerung im Hintergrund den öffentlichen stabilen Feed: <https://github.com/axefe/whatnot-stream-tracker/releases/latest/download/latest.json>.
- Ein neuer stabiler Windows-x64-Release wird angezeigt. Der Download und die Installation starten erst nach ausdrücklicher Bestätigung.
- Vor dem Start werden HTTPS, Dateigröße, MZ-Dateikopf und SHA-256 geprüft. Ein abgebrochener oder fehlerhafter Download wird nicht installiert.
- GitHub-Releases müssen die versionierte Setup-Datei und `latest.json` als dauerhafte Assets enthalten. Der Windows-Workflow erstellt das Manifest mit SHA-256 und veröffentlicht beide Assets automatisch, wenn ein passender Versions-Tag `vX.Y.Z` gepusht wird.
- Ein Push auf `main` baut und testet die App auf einem Windows-Runner und stellt das Setup als kurzlebiges Actions-Artefakt (7 Tage) bereit; er erstellt **keinen** öffentlichen Release.
- **Einmaliger Umstieg:** v1.4.0 hat eine leere Feed-URL und kann sich nicht selbst finden. Daher muss mindestens v1.4.1 einmal manuell installiert werden. v1.4.3-Nutzer erhalten v1.4.4 über die Update-Funktion; ab dann findet die App zukünftige stabile Updates selbst.

### Einen Release veröffentlichen

Die Versionsnummer in `installer/versions.json`, `tracker/gui/main_window.py`, `installer/build-assets/desktop.iss` und `installer/build_desktop.ps1` muss übereinstimmen. Für jeden Tag muss außerdem `installer/release-notes/vX.Y.Z.txt` vorhanden sein. Nach grünem Windows-CI wird der passende Tag gepusht; nur dann wird ein öffentlicher GitHub-Release erstellt:

```powershell
git tag v1.4.4
git push origin v1.4.4
```

Der Tag muss exakt zur `setup_version` passen. Der Workflow testet und baut Windows x64, erstellt `latest.json` aus der fertigen Setup-Datei und deren SHA-256 und veröffentlicht Setup plus Manifest als Release-Assets. **Dieser Tag/Release wird nicht durch diese Quellcodeänderung erzeugt.**

## Tracking und Dateien

- **Pause/Fortsetzen** hält dieselbe Sitzung und dieselbe XLSX-Datei offen.
- **Beenden** schließt die Sitzung. Ein erneuter Start erzeugt eine neue, fortlaufend nummerierte XLSX-Datei; vorhandene Dateien werden nicht überschrieben.
- Jede Sitzung schreibt Verkäufe in ein Blatt „Verkäufe“ mit Spot, Preis und Sicherheit.
- Die CSV-Datei bleibt ein fortlaufender Export mit Zeitstempel, Spot, Endpreis, Rohpreis, Konfidenz und Notizen.
- Erkennung und Speicherung laufen lokal. OCR kann sich verlesen; kontrolliere Preise stichprobenartig.

## Windows-Setup.exe bauen

Dieses Quellpaket enthält keine fertige Setup.exe. Für einen lokalen Build brauchst du Windows x64, Internetzugang, PowerShell und Inno Setup 6 oder 7. Das Buildskript verwendet Python 3.14.11 x64 und verifiziert seine Downloads. Für den Tesseract-Installer muss PowerShell erhöht laufen: **PowerShell als Administrator öffnen**.

Im entpackten Projektordner:

```powershell
.\installer\build_desktop.ps1
```

Das Skript führt die Tests aus, baut die App mit PyInstaller und kompiliert das eigenständige Setup. Das erwartete Ergebnis ist:

```text
dist\Whatnot-Stream-Tracker-v1.4.4-Setup.exe
```

Auf GitHub kann stattdessen der Windows-Workflow den Build übernehmen. Wenn ein lokaler Test wegen fehlender Linux-/Qt-Bibliotheken nicht startet, ist das kein Ersatz für die Windows-CI-Abnahme.

## Tests

Mit den Laufzeitabhängigkeiten aus `requirements.txt`:

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Vor Veröffentlichung zusätzlich den Windows-Build, die Installation/Aktualisierung auf einem sauberen Windows-x64-PC, OCR und CSV-/XLSX-Ausgabe abnehmen. Das Setup ist nicht code-signiert; SHA-256 schützt den Download gegen Abweichungen zum HTTPS-Manifest, ersetzt aber keine Authenticode-Signatur.
