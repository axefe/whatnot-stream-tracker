[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$InstallDir
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$InstallDir = [System.IO.Path]::GetFullPath($InstallDir)
$RuntimeDir = Join-Path $InstallDir 'runtime'
$LogPath = Join-Path $InstallDir 'setup-v1.log'
$DownloadFiles = New-Object System.Collections.Generic.List[string]

function Write-SetupLog {
    param([string]$Message)
    $line = '{0} {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message
    Add-Content -LiteralPath $LogPath -Value $line -Encoding UTF8
    Write-Host $Message
}

function Get-PythonVersion {
    param([string]$Executable)
    if (-not (Test-Path -LiteralPath $Executable -PathType Leaf)) { return $null }
    try {
        $output = & $Executable -c 'import sys; print("{}.{}.{}".format(*sys.version_info[:3]))' 2>$null
        if ($LASTEXITCODE -eq 0 -and $output -match '^\s*(\d+\.\d+\.\d+)\s*$') {
            return [Version]$Matches[1]
        }
    }
    catch { }
    return $null
}

function Test-Python64Bit {
    param([string]$Executable)
    if (-not (Test-Path -LiteralPath $Executable -PathType Leaf)) { return $false }
    try {
        $output = & $Executable -c 'import struct; print(struct.calcsize("P") * 8)' 2>$null
        return ($LASTEXITCODE -eq 0 -and $output -match '^\s*64\s*$')
    }
    catch { return $false }
}

function Get-PythonCandidates {
    $paths = New-Object System.Collections.Generic.List[string]
    $command = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($command -and $command.Source -notmatch '\\WindowsApps\\') {
        $paths.Add($command.Source)
    }

    $launcher = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($launcher) {
        try {
            $lines = & $launcher.Source -0p 2>$null
            foreach ($line in $lines) {
                if ($line -match '([A-Za-z]:\\.*?python(?:w)?\.exe)\s*$') {
                    $paths.Add($Matches[1])
                }
            }
        }
        catch { }
    }

    $registryRoots = @(
        'HKCU:\Software\Python\PythonCore',
        'HKLM:\Software\Python\PythonCore',
        'HKLM:\Software\WOW6432Node\Python\PythonCore'
    )
    foreach ($root in $registryRoots) {
        if (Test-Path $root) {
            foreach ($entry in (Get-ChildItem $root -ErrorAction SilentlyContinue)) {
                $installKey = Join-Path $entry.PSPath 'InstallPath'
                if (Test-Path $installKey) {
                    $installPath = (Get-Item $installKey).GetValue('')
                    if ($installPath) {
                        $paths.Add((Join-Path $installPath 'python.exe'))
                    }
                }
            }
        }
    }

    return $paths | Where-Object { $_ } | Select-Object -Unique
}

function Find-CompatiblePython {
    param([Version]$Minimum, [Version]$MaximumExclusive)
    $valid = @()
    foreach ($path in (Get-PythonCandidates)) {
        if (-not (Test-Python64Bit -Executable $path)) { continue }
        $version = Get-PythonVersion -Executable $path
        if ($version -and $version.Major -eq 3 -and $version -ge $Minimum -and $version -lt $MaximumExclusive) {
            $valid += [PSCustomObject]@{ Path = $path; Version = $version }
        }
    }
    return $valid | Sort-Object Version -Descending | Select-Object -First 1
}

function Get-TesseractVersion {
    param([string]$Executable)
    if (-not (Test-Path -LiteralPath $Executable -PathType Leaf)) { return $null }
    try {
        $line = & $Executable --version 2>$null | Select-Object -First 1
        if ($line -match 'tesseract\s+v?(\d+(?:\.\d+){2,3})') {
            return [Version]$Matches[1]
        }
    }
    catch { }
    return $null
}

function Get-TesseractCandidates {
    $paths = New-Object System.Collections.Generic.List[string]
    $command = Get-Command tesseract.exe -ErrorAction SilentlyContinue
    if ($command) { $paths.Add($command.Source) }

    $known = @(
        (Join-Path $env:ProgramFiles 'Tesseract-OCR\tesseract.exe'),
        (Join-Path ${env:ProgramFiles(x86)} 'Tesseract-OCR\tesseract.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Tesseract-OCR\tesseract.exe'),
        (Join-Path $RuntimeDir 'tesseract-v1\tesseract.exe')
    )
    foreach ($path in $known) {
        if ($path) { $paths.Add($path) }
    }
    return $paths | Where-Object { $_ } | Select-Object -Unique
}

function Find-CompatibleTesseract {
    param([Version]$Minimum)
    $valid = @()
    foreach ($path in (Get-TesseractCandidates)) {
        $version = Get-TesseractVersion -Executable $path
        if ($version -and $version -ge $Minimum) {
            $valid += [PSCustomObject]@{ Path = $path; Version = $version }
        }
    }
    return $valid | Sort-Object Version -Descending | Select-Object -First 1
}

function Get-VerifiedDownload {
    param(
        [string]$Url,
        [string]$Sha256,
        [string]$Label
    )
    $extension = [System.IO.Path]::GetExtension(([Uri]$Url).AbsolutePath)
    if (-not $extension) { $extension = '.bin' }
    $destination = Join-Path $env:TEMP ('whatnot-v1-' + [Guid]::NewGuid().ToString('N') + $extension)
    $DownloadFiles.Add($destination)

    Write-SetupLog "Lade $Label von der veröffentlichten Bezugsquelle herunter ..."
    Invoke-WebRequest -Uri $Url -OutFile $destination -UseBasicParsing
    $actual = (Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $Sha256.ToLowerInvariant()) {
        throw "SHA-256-Prüfung für $Label fehlgeschlagen. Die Datei wird nicht ausgeführt."
    }
    return $destination
}

try {
    New-Item -ItemType Directory -Force -Path $InstallDir, $RuntimeDir, (Join-Path $InstallDir 'Ergebnisse') | Out-Null
    Write-SetupLog 'Prüfe Voraussetzungen für Whatnot Stream Tracker Setup v1.0.0.'

    if (-not [Environment]::Is64BitOperatingSystem) {
        throw 'Dieses Setup v1.0.0 unterstützt derzeit nur Windows 64-bit.'
    }
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

    $manifestPath = Join-Path $PSScriptRoot 'versions.json'
    $manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json

    # Eine vorhandene CPython-3.14-Installation wird verwendet, sofern sie mindestens
    # den geprüften Patchstand hat. Neuere Major/Minor-Versionen bleiben unberührt.
    $pythonMinimum = [Version]$manifest.python.minimum_compatible
    $pythonMaximum = [Version]$manifest.python.maximum_compatible_exclusive
    $python = Find-CompatiblePython -Minimum $pythonMinimum -MaximumExclusive $pythonMaximum
    if ($python) {
        $pythonExe = $python.Path
        Write-SetupLog "Verwende vorhandenes Python $($python.Version)."
    }
    else {
        $pythonTarget = Join-Path $RuntimeDir ('python-' + $manifest.python.version)
        $pythonExe = Join-Path $pythonTarget 'python.exe'
        $currentRuntimeVersion = Get-PythonVersion -Executable $pythonExe
        if (-not $currentRuntimeVersion -or $currentRuntimeVersion -lt $pythonMinimum) {
            $pythonInstaller = Get-VerifiedDownload -Url $manifest.python.url -Sha256 $manifest.python.sha256 -Label ('Python ' + $manifest.python.version)
            Write-SetupLog "Installiere Python $($manifest.python.version) app-lokal für dieses Programm."
            $pythonArgs = '/quiet InstallAllUsers=0 PrependPath=0 Include_launcher=0 Include_test=0 Include_pip=1 TargetDir="' + $pythonTarget + '"'
            $process = Start-Process -FilePath $pythonInstaller -ArgumentList $pythonArgs -Wait -PassThru
            if ($process.ExitCode -notin @(0, 3010)) {
                throw "Python-Setup wurde mit Exitcode $($process.ExitCode) beendet."
            }
            $currentRuntimeVersion = Get-PythonVersion -Executable $pythonExe
            if (-not $currentRuntimeVersion -or $currentRuntimeVersion -lt $pythonMinimum) {
                throw 'Python wurde nicht erfolgreich installiert oder die installierte Version ist zu alt.'
            }
        }
        Write-SetupLog "Verwende app-lokales Python $currentRuntimeVersion."
    }

    $tesseractMinimum = [Version]$manifest.tesseract.version
    $tesseract = Find-CompatibleTesseract -Minimum $tesseractMinimum
    if ($tesseract) {
        $tesseractExe = $tesseract.Path
        Write-SetupLog "Verwende vorhandenes Tesseract $($tesseract.Version)."
    }
    else {
        $tesseractTarget = Join-Path $RuntimeDir 'tesseract-v1'
        $tesseractExe = Join-Path $tesseractTarget 'tesseract.exe'
        $currentTesseractVersion = Get-TesseractVersion -Executable $tesseractExe
        if (-not $currentTesseractVersion -or $currentTesseractVersion -lt $tesseractMinimum) {
            New-Item -ItemType Directory -Force -Path $tesseractTarget | Out-Null
            $tesseractInstaller = Get-VerifiedDownload -Url $manifest.tesseract.url -Sha256 $manifest.tesseract.sha256 -Label ('Tesseract ' + $manifest.tesseract.version)
            Write-SetupLog "Installiere Tesseract $($manifest.tesseract.version) app-lokal für dieses Programm."
            $tesseractArgs = '/S /D=' + $tesseractTarget
            $process = Start-Process -FilePath $tesseractInstaller -ArgumentList $tesseractArgs -Wait -PassThru
            if ($process.ExitCode -ne 0) {
                throw "Tesseract-Setup wurde mit Exitcode $($process.ExitCode) beendet."
            }
            $currentTesseractVersion = Get-TesseractVersion -Executable $tesseractExe
            if (-not $currentTesseractVersion -or $currentTesseractVersion -lt $tesseractMinimum) {
                throw 'Tesseract wurde nicht erfolgreich installiert oder ist nicht am erwarteten Ort vorhanden.'
            }
        }
        Write-SetupLog "Verwende app-lokales Tesseract $currentTesseractVersion."
    }

    # Modelle werden separat und mit SHA-256-Prüfung installiert, damit deu+eng
    # auch bei schon vorhandener Tesseract-Installation sicher verfügbar sind.
    $tessdataDir = Join-Path $RuntimeDir 'tessdata-v1'
    New-Item -ItemType Directory -Force -Path $tessdataDir | Out-Null
    foreach ($language in @('deu', 'eng')) {
        $item = $manifest.traineddata.$language
        $modelPath = Join-Path $tessdataDir ($language + '.traineddata')
        if (Test-Path -LiteralPath $modelPath) {
            $existingHash = (Get-FileHash -LiteralPath $modelPath -Algorithm SHA256).Hash.ToLowerInvariant()
            if ($existingHash -ne $item.sha256.ToLowerInvariant()) {
                throw "Vorhandene Sprachdatei $language.traineddata stimmt nicht mit dem geprüften Setup überein; sie wurde nicht überschrieben."
            }
        }
        else {
            $download = Get-VerifiedDownload -Url $item.url -Sha256 $item.sha256 -Label ("Tesseract-Sprachmodell $language")
            Copy-Item -LiteralPath $download -Destination $modelPath
        }
    }

    $venvDir = Join-Path $InstallDir '.venv'
    $venvPython = Join-Path $venvDir 'Scripts\python.exe'
    $existingVenvVersion = Get-PythonVersion -Executable $venvPython
    if (-not $existingVenvVersion) {
        if (Test-Path -LiteralPath $venvDir) {
            throw 'Der vorhandene .venv-Ordner ist nicht verwendbar. Er wurde nicht gelöscht; bitte sichere ihn und benenne ihn um, dann Setup erneut starten.'
        }
        Write-SetupLog 'Erstelle isolierte Python-Umgebung für die Tracker-Bibliotheken.'
        & $pythonExe -m venv $venvDir
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $venvPython)) {
            throw 'Die isolierte Python-Umgebung konnte nicht erstellt werden.'
        }
    }
    elseif (-not (Test-Python64Bit -Executable $venvPython) -or $existingVenvVersion -lt $pythonMinimum -or $existingVenvVersion -ge $pythonMaximum) {
        throw "Die bestehende Tracker-Umgebung verwendet eine nicht kompatible Python-Architektur oder Version $existingVenvVersion und wird nicht automatisch gelöscht. Sichere/benenne .venv um und starte das Setup erneut."
    }

    $requirements = Join-Path $PSScriptRoot 'requirements-lock.txt'
    Write-SetupLog 'Installiere geprüfte Python-Bibliotheken in der isolierten Tracker-Umgebung.'
    & $venvPython -m pip install --disable-pip-version-check --upgrade -r $requirements
    if ($LASTEXITCODE -ne 0) { throw 'Die Python-Bibliotheken konnten nicht vollständig installiert werden.' }
    & $venvPython -c 'import mss, PIL, pytesseract, openpyxl, et_xmlfile, packaging'
    if ($LASTEXITCODE -ne 0) { throw 'Der Importtest der installierten Python-Bibliotheken ist fehlgeschlagen.' }

    $configPath = Join-Path $InstallDir 'config.json'
    if (Test-Path -LiteralPath $configPath) {
        $config = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json
    }
    else {
        $config = Get-Content -LiteralPath (Join-Path $InstallDir 'config.example.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    }
    if (-not $config.ocr) {
        $config | Add-Member -NotePropertyName ocr -NotePropertyValue ([PSCustomObject]@{}) -Force
    }
    $config.ocr.tesseract_cmd = $tesseractExe
    $config.ocr.tessdata_dir = $tessdataDir
    $json = $config | ConvertTo-Json -Depth 20
    $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($configPath, $json, $utf8NoBom)

    Write-SetupLog 'Voraussetzungen, Sprachmodelle und Python-Module wurden eingerichtet.'
    Write-SetupLog "Tesseract: $tesseractExe"
    Write-SetupLog "Tracker-Ergebnisse: $(Join-Path $InstallDir 'Ergebnisse')"
    exit 0
}
catch {
    Write-SetupLog ('FEHLER: ' + $_.Exception.Message)
    Write-SetupLog "Details stehen in $LogPath"
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
finally {
    foreach ($file in $DownloadFiles) {
        if (Test-Path -LiteralPath $file) {
            Remove-Item -LiteralPath $file -Force -ErrorAction SilentlyContinue
        }
    }
}
