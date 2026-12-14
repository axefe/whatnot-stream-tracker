# Whatnot Stream Tracker Desktop-Setup v1.4.0

## Ziel

Eigenständiges Windows-x64-Setup für den Whatnot Stream Tracker mit UI nach Konzept v3. Das Setup enthält die Desktop-App, PySide6 und Tesseract samt deutschen und englischen OCR-Sprachmodellen. Auf dem Ziel-PC sind weder Python noch Tesseract separat erforderlich. v1.4.0 ergänzt einen integrierten Update-Dialog mit geprüftem Download und bestätigter Installation.

## Windows-Build

Voraussetzungen auf dem Build-Rechner:

- Windows x64 und Internetzugang
- PowerShell 5.1 oder neuer
- Inno Setup 6 oder 7 (ISCC.exe); das Buildskript erkennt beide Versionen

Wenn die automatische Update-Suche aktiv sein soll, muss vor dem Build eine permanente, öffentlich erreichbare HTTPS-URL zu latest.json in tracker/update_config.py stehen. Das Repo https://github.com/axefe/whatnot-stream-tracker ist derzeit privat; weil die App keine GitHub-Anmeldedaten besitzt, bleibt UPDATE_MANIFEST_URL bis zu einer öffentlichen Hosting-Entscheidung leer. Wird dieses Repo öffentlich, ist https://github.com/axefe/whatnot-stream-tracker/releases/latest/download/latest.json als Feed-Endpunkt vorgesehen.

Im Projektordner ausführen:

```powershell
.\installer\build_desktop.ps1
```

Das Skript findet eine passende Python-3.14.11-x64-Installation oder lädt den offiziellen Installer und prüft dessen SHA-256. Danach werden gepinnte, gehashte Build-Abhängigkeiten installiert, alle Tests ausgeführt, die GUI mit PyInstaller gebaut und Inno Setup ausgeführt. Tesseract und Sprachdaten werden ebenfalls verifiziert und in das Paket eingebettet.

Ein kurzer ASCII-Pfad wie `C:\WST140` wird für den Build empfohlen. Build-Zwischendateien werden nach Erfolg oder Fehler bereinigt, sofern `-KeepWorkDir` nicht angegeben wurde.

Ergebnis:

```text
dist\Whatnot-Stream-Tracker-v1.4.0-Setup.exe
```

## Update-Release veröffentlichen

Für jeden zukünftigen Release müssen die Setup.exe und das zugehörige `latest.json` über dauerhafte öffentliche HTTPS-URLs abrufbar sein. GitHub-Actions-Artefakte mit begrenzter Aufbewahrungsfrist eignen sich nicht als Update-Feed.

Nach dem Windows-Build erstellt dieses Skript ein Manifest mit der SHA-256 der Setup-Datei. Beispiel für v1.4.1 (URLs und Hinweise anpassen):

```powershell
.\installer\create_update_manifest.ps1 `
  -Version 1.4.1 `
  -SetupPath .\dist\Whatnot-Stream-Tracker-v1.4.1-Setup.exe `
  -DownloadUrl "https://github.com/axefe/whatnot-stream-tracker/releases/download/v1.4.1/Whatnot-Stream-Tracker-v1.4.1-Setup.exe" `
  -ReleaseNotes "Fehlerbehebungen und Verbesserungen" `
  -OutputPath .\dist\latest.json
```

Die Datei enthält die feste Produkt-ID, Kanal `stable`, Plattform `windows-x64`, Version, Setup-URL, SHA-256 und Klartext-Versionshinweise. Ein bestehender Ausgabepfad wird nicht überschrieben.

## CI-Build und Abnahme

`.github/workflows/build-windows-setup.yml` baut das Paket auf einem Windows-x64-Runner. Das Setup wird als GitHub-Actions-Artefakt für sieben Tage bereitgestellt; es wird nicht automatisch als dauerhafter Update-Release veröffentlicht.

Der Build wurde in der Linux-Arbeitsumgebung nicht ausgeführt. Vor Weitergabe der Setup.exe auf einem sauberen Windows-x64-PC Installation, Erststart, Bildschirmaufnahme, OCR und CSV-/XLSX-Ausgabe prüfen. Zusätzlich den In-App-Updater vom installierten v1.4.0 zu einer späteren Testversion durchspielen.

## Bekannte Grenzen

- Windows 10 1809 oder neuer, x64.
- Das Setup ist nicht code-signiert; Windows SmartScreen kann eine Warnung zeigen.
- SHA-256 vergleicht den Download mit dem HTTPS-Manifest, ersetzt aber keine Authenticode-Signatur.
- `installer\\build.ps1` und `installer\\Setup.iss` sind Altdateien für das v1.0-Online-Setup. Für v1.4.0 nur `installer\\build_desktop.ps1` ausführen.
