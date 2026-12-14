# Whatnot Stream Tracker v1.4.0

Windows-x64-App zum lokalen Erfassen von Whatnot-Verkäufen. Dieses Quellpaket baut auf v1.3.1 und dem UI/UX-Konzept v3 auf. Neu in v1.4.0 ist ein Update-Dialog mit automatischer und manueller Suche, geprüftem Download und einem bestätigten Ein-Klick-Installationsablauf.

## Oberfläche und Funktionen

- Drei Bereiche: **Tracken**, **Bildschirm**, **Einstellungen**.
- Dunkel- und Hell-Theme, Gold-Akzent, abgerundete Flächen und gebündelte Schrift **Nunito** (SIL Open Font License 1.1).
- Die Kopfzeile bleibt links bewusst frei; die Navigation ist exakt zentriert. Der Sonne/Mond-Schalter ist im Header und unter Darstellung in den Einstellungen icon-only und ohne sichtbare Beschriftung.
- Die v3-Navigation hat Symbol-Tabs mit gleitender Fläche; Seitenwechsel und Statushinweise blenden kurz ein. „Bewegung reduzieren“ schaltet die Übergänge ab.
- Tracken: Status, Auswahlstatus, Sitzungsdauer (steht in Pause still), Anzahl gespeicherter Verkäufe, zuletzt gespeicherter Verkauf mit Preis/Sicherheit.
- Bildschirm: Live-Vorschau mit gestricheltem Leerzustand, Bereichs-Chip und Live-Status; Bereichsauswahl mit Maßanzeige, Eckgriffen, Esc/Enter und Bestätigung. Der Bereich wird auf dem Monitor gewählt, auf dem das Hauptfenster liegt.
- Einstellungen: Ausgabeordner, Prüfintervall (0,25–10 s, Standard 1 s), Theme, „Bewegung reduzieren“ und **Nach Updates suchen**.
- Vorschau im Leerlauf wird etwa alle 1,4 s aktualisiert. Während des Trackings läuft OCR im konfigurierten Intervall.
- Der Ausgabeordner bestimmt XLSX- und CSV-Ziel gemeinsam. Die Fußzeile öffnet den Ausgabeordner.

## Update-Funktion

- Beim Programmstart wird nach einer kurzen Verzögerung nach einem neueren stabilen Windows-x64-Release gesucht. Die Suche läuft im Hintergrund und blockiert die Oberfläche nicht.
- Ein neuer Release öffnet einen Dialog mit Versionshinweisen. **Jetzt aktualisieren** startet den Download; **Später** unterdrückt nur diese Version bei automatischen Hinweisen. Eine manuelle Suche bleibt jederzeit möglich.
- Vor dem Start werden HTTPS, Dateigröße, MZ-Dateikopf und SHA-256 geprüft. Erst danach wird der per HTTPS gelieferte und per SHA-256 verifizierte Setup-Installer nach ausdrücklichem Klick gestartet. Die App schließt sich, Inno Setup aktualisiert die bestehende Installation, danach wird die App neu gestartet.
- Download kann abgebrochen werden. Ein fehlgeschlagener Download wird nicht installiert; bei einem Installer-Fehler bleibt das geprüfte Setup zur manuellen Wiederholung erhalten.
- **Feed-Status:** Das Release-Repo https://github.com/axefe/whatnot-stream-tracker ist derzeit privat. Der In-App-Updater hat keine GitHub-Anmeldedaten; private Release-Assets sind für installierte Apps daher nicht erreichbar. UPDATE_MANIFEST_URL bleibt absichtlich leer und die Netzwerksuche aus. Wird das Repo öffentlich, kann https://github.com/axefe/whatnot-stream-tracker/releases/latest/download/latest.json als stabile Feed-URL genutzt werden; zu jedem Release müssen latest.json und die jeweilige Setup.exe als Release-Assets angehängt werden. Der erstmalige Wechsel von v1.3.1 auf v1.4.0 erfordert weiterhin eine manuelle Installation.
- Für jeden zukünftigen Release müssen `latest.json` und die dazugehörige Setup.exe dauerhaft und öffentlich erreichbar sein. Beispiel zum Erzeugen des Manifests nach dem Windows-Build:

```powershell
.\installer\create_update_manifest.ps1 `
  -Version 1.4.1 `
  -SetupPath .\dist\Whatnot-Stream-Tracker-v1.4.1-Setup.exe `
  -DownloadUrl "https://github.com/axefe/whatnot-stream-tracker/releases/download/v1.4.1/Whatnot-Stream-Tracker-v1.4.1-Setup.exe" `
  -ReleaseNotes "Fehlerbehebungen und Verbesserungen" `
  -OutputPath .\dist\latest.json
```

Der GitHub-Release-Link funktioniert erst, wenn das Repository öffentlich ist; bei einem anderen öffentlichen Host müssen Feed- und Setup-URL entsprechend angepasst werden.

## Tracking und Dateien

- **Pause/Fortsetzen** hält dieselbe Sitzung und dieselbe XLSX-Datei offen.
- **Beenden** schließt die Sitzung. Ein erneuter Start erzeugt eine neue, fortlaufend nummerierte XLSX-Datei; vorhandene Dateien werden nicht überschrieben.
- Jede Sitzung schreibt Verkäufe in ein Blatt „Verkäufe“ mit Spot, Preis und Sicherheit.
- Die CSV-Datei bleibt ein fortlaufender Export mit Zeitstempel, Spot, Endpreis, Rohpreis, Konfidenz und Notizen.
- Die GUI zeigt weder OCR-Rohtext noch eine In-App-Verkaufshistorie, Charts oder manuelle Datensatzkorrektur.
- Erkennung und Speicherung laufen lokal. OCR kann sich verlesen; kontrolliere Preise stichprobenartig.

## Windows-Setup.exe bauen

Dieses ZIP ist **Quellcode mit Buildskript**, keine fertige Setup.exe. Für das Setup brauchst du Windows x64, Internetzugang, PowerShell und **Inno Setup 6 oder 7**. Der Build benötigt selbst Python 3.14.11 x64 (das Skript findet oder lädt es mit SHA-256-Prüfung). Python und Tesseract werden in die fertige App eingebettet; auf dem späteren Ziel-PC müssen sie nicht separat installiert werden.

1. Die Feed-URL nur setzen, wenn sie für alle Nutzer öffentlich und ohne Anmeldung abrufbar ist. Für das derzeit private GitHub-Repo bleibt sie leer und der Updater deaktiviert.
2. ZIP in einen einfachen ASCII-Pfad entpacken, z. B. `C:\WST140`.
3. Inno Setup 6 oder 7 auf dem Build-PC installieren.
4. PowerShell im entpackten Projektordner öffnen und ausführen:

```powershell
.\installer\build_desktop.ps1
```

Das Skript prüft die gepinnten Build-Abhängigkeiten, führt die Tests aus, baut die App mit PyInstaller und kompiliert das Setup. Die erwartete Ausgabe ist:

```text
dist\Whatnot-Stream-Tracker-v1.4.0-Setup.exe
```

Wenn der Build fehlschlägt, bleibt ein eventuell vorhandener Installer erhalten. `-KeepWorkDir` lässt temporäre Diagnosedateien für die Fehlersuche liegen. Der Build kann nicht unter Linux ausgeführt werden.

**Wichtig:** Für diese Desktop-App `installer\\build_desktop.ps1` verwenden. `installer\\build.ps1` und `installer\\Setup.iss` sind das alte v1.0-Online-Setup und nicht der aktuelle Desktop-Build.

## Tests

Mit den Laufzeitabhängigkeiten aus `requirements.txt`:

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Der Quellcode wird hier unter Linux getestet. Windows-Setup-Build, UAC/Installationsablauf, aktualisierte Installation und Neustart müssen nach Freigabe auf Windows x64 geprüft werden.

## Versionshinweis

v1.4.0 basiert auf v1.3.1. Die Tracking-, OCR-, Parser-, Zustands-, Capture- und CSV-/XLSX-Writer-Logik bleibt gegenüber v1.3.1 unverändert; die v3-Änderung betrifft die Oberfläche. Der Updater prüft Releases über HTTPS/SHA-256.
