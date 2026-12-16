# Whatnot Stream Tracker Desktop-Setup v1.4.4

## Ziel

Eigenständiges Windows-x64-Setup für den Whatnot Stream Tracker mit UI nach Konzept v3. Das Setup enthält die Desktop-App, PySide6 und Tesseract samt deutschen und englischen OCR-Sprachmodellen. v1.4.4 berechnet die Breite aller Navigationstabs aus den Qt-Text-/Icon-Maßen, damit „Einstellungen“ vollständig sichtbar bleibt; alle Tabs sind gleich breit, die Leiste bleibt mittig und der Auswahlindikator animiert auf die echte Tab-Geometrie. v1.4.1 aktivierte den öffentlichen Update-Feed; Nutzer von v1.4.0 müssen mindestens v1.4.1 einmalig manuell installieren.

## Öffentlicher Update-Feed

Die Anwendung verwendet ohne GitHub-Anmeldedaten den HTTPS-Endpunkt:

```text
https://github.com/axefe/whatnot-stream-tracker/releases/latest/download/latest.json
```

Jeder stabile GitHub-Release muss `latest.json` und `Whatnot-Stream-Tracker-vX.Y.Z-Setup.exe` als Assets enthalten. Das Manifest enthält die SHA-256-Prüfsumme genau dieser Setup-Datei.

## Windows-Build

Voraussetzungen für einen lokalen Build:

- Windows x64 und Internetzugang
- PowerShell 5.1 oder neuer
- Inno Setup 6 oder 7 (ISCC.exe)
- PowerShell als Administrator, da der gepinnte Tesseract-Installer erhöhte Rechte anfordert

Im Projektordner:

```powershell
.\installer\build_desktop.ps1
```

Das Skript findet eine passende Python-3.14.11-x64-Installation oder lädt den offiziellen Installer und prüft dessen SHA-256. Danach werden gehashte Build-Abhängigkeiten installiert, alle Tests ausgeführt, die GUI mit PyInstaller gebaut und Inno Setup ausgeführt. Tesseract und Sprachdaten werden ebenfalls verifiziert und eingebettet.

Ergebnis:

```text
dist\Whatnot-Stream-Tracker-v1.4.4-Setup.exe
```

## CI und dauerhafte Release-Veröffentlichung

`.github/workflows/build-windows-setup.yml` unterscheidet zwei Abläufe:

- Push auf `main` oder manuelle Ausführung auf einem Branch: Windows-Tests und Build; das Setup wird als Actions-Artefakt für 7 Tage bereitgestellt. Kein Release wird veröffentlicht.
- Push eines Tags `vX.Y.Z`: Der Workflow prüft, dass der Tag exakt `installer/versions.json` entspricht, baut und testet Windows x64, erzeugt `latest.json` mit der SHA-256 der Setup-Datei und veröffentlicht Setup plus Manifest als dauerhafte öffentliche GitHub-Release-Assets.

Vor jedem Release müssen `APP_VERSION`, `setup_version`, Inno-Produktversion, Buildskript-Version und der Tag übereinstimmen. Lege außerdem die Klartext-Release-Notizen unter `installer/release-notes/vX.Y.Z.txt` ab. Erst der bewusste Push des passenden Tags löst die öffentliche Veröffentlichung aus:

```powershell
git tag v1.4.4
git push origin v1.4.4
```

Dieser Quellcode-Stand erstellt oder pusht selbst **keinen** Release-Tag. Der v1.4.4-Release ist erst für Nutzer verfügbar, nachdem der Windows-Workflow erfolgreich gelaufen ist und die Assets angehängt hat.

## Bekannte Grenzen

- Windows 10 1809 oder neuer, x64.
- Das Setup ist nicht code-signiert; Windows SmartScreen kann eine Warnung zeigen.
- SHA-256 vergleicht den Download mit dem HTTPS-Manifest, ersetzt aber keine Authenticode-Signatur.
- `installer\\build.ps1` und `installer\\Setup.iss` sind Altdateien für das v1.0-Online-Setup. Für aktuelle Desktop-Releases nur `installer\\build_desktop.ps1` verwenden.
