[CmdletBinding()]
param(
    [switch]$SkipTests,
    [switch]$KeepWorkDir
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$InstallerDir = $PSScriptRoot
$VersionFile = Join-Path $InstallerDir 'versions.json'
$Requirements = Join-Path $InstallerDir 'build-assets\requirements-win.lock.txt'
$SpecFile = Join-Path $InstallerDir 'build-assets\desktop_app.spec'
$IssFile = Join-Path $InstallerDir 'build-assets\desktop.iss'
$DistDir = Join-Path $ProjectRoot 'dist'
$BuildDir = Join-Path $ProjectRoot 'build'
$RuntimeStage = Join-Path $InstallerDir '.runtime-build'
$LockPath = Join-Path $env:TEMP 'whatnot-desktop-build.lock'

$Lock = $null
$WorkDir = $null
$BuildDirCreated = $false
$RuntimeStageCreated = $false
$OutputSetup = $null
$OutputHash = $null

function Get-Sha256([string]$Path) {
    (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToUpperInvariant()
}

function Invoke-VerifiedDownload {
    param(
        [Parameter(Mandatory = $true)][string]$Url,
        [Parameter(Mandatory = $true)][string]$Destination,
        [Parameter(Mandatory = $true)][string]$ExpectedSha256,
        [Parameter(Mandatory = $true)][string]$Label
    )
    if (-not $Url.StartsWith('https://', [StringComparison]::OrdinalIgnoreCase)) {
        throw "$Label muss über HTTPS geladen werden."
    }
    if ($ExpectedSha256 -notmatch '^[A-Fa-f0-9]{64}$') {
        throw "$Label hat keine gültige SHA-256-Prüfsumme im versions.json-Manifest."
    }
    if (Test-Path -LiteralPath $Destination) { Remove-Item -LiteralPath $Destination -Force }
    Write-Host "Lade $Label …"
    Invoke-WebRequest -Uri $Url -OutFile $Destination -UseBasicParsing
    $Actual = Get-Sha256 $Destination
    if ($Actual -ne $ExpectedSha256.ToUpperInvariant()) {
        Remove-Item -LiteralPath $Destination -Force -ErrorAction SilentlyContinue
        throw "SHA-256-Prüfung für $Label fehlgeschlagen; die Datei wurde verworfen."
    }
}

function Get-PythonInfo([string]$Executable) {
    if (-not $Executable -or -not (Test-Path -LiteralPath $Executable -PathType Leaf)) { return $null }
    try {
        $Output = & $Executable -c "import sys,struct; print(sys.version_info[0],sys.version_info[1],sys.version_info[2],struct.calcsize(chr(80))*8)"
        if ($LASTEXITCODE -ne 0 -or -not $Output) { return $null }
        $Parts = ($Output -join ' ').Trim() -split '\s+'
        if ($Parts.Count -ne 4) { return $null }
        $VersionText = '{0}.{1}.{2}' -f $Parts[0], $Parts[1], $Parts[2]
        return [pscustomobject]@{ version = $VersionText; bits = [int]$Parts[3] }
    } catch { return $null }
}
function Find-OrInstallPython {
    param(
        [Parameter(Mandatory = $true)][string]$Version,
        [Parameter(Mandatory = $true)][string]$InstallerPath,
        [Parameter(Mandatory = $true)][string]$TargetDirectory,
        [Parameter(Mandatory = $true)]$PythonManifest
    )

    $Candidates = New-Object System.Collections.Generic.List[string]
    $PythonCommand = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($PythonCommand -and $PythonCommand.Source -notmatch '\\WindowsApps\\') {
        $Candidates.Add($PythonCommand.Source)
    }
    $Launcher = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($Launcher) {
        try {
            foreach ($Line in (& $Launcher.Source -0p 2>$null)) {
                if ($Line -match '([A-Za-z]:\\.*?python(?:w)?\.exe)\s*$') { $Candidates.Add($Matches[1]) }
            }
        } catch { }
    }
    foreach ($Candidate in @(
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python314\python.exe'),
        (Join-Path $env:ProgramFiles 'Python314\python.exe'),
        (Join-Path ${env:ProgramFiles(x86)} 'Python314\python.exe')
    )) {
        if ($Candidate) { $Candidates.Add($Candidate) }
    }

    foreach ($Candidate in ($Candidates | Select-Object -Unique)) {
        $Info = Get-PythonInfo $Candidate
        if ($Info -and $Info.version -eq $Version -and $Info.bits -eq 64) {
            Write-Host "Verwende vorhandenes Python $Version (x64)."
            return $Candidate
        }
    }

    Invoke-VerifiedDownload -Url $PythonManifest.url -Destination $InstallerPath -ExpectedSha256 $PythonManifest.sha256 -Label "Python $Version x64"
    $Arguments = @(
        '/quiet', 'InstallAllUsers=0', 'PrependPath=0', 'Include_launcher=0',
        'Include_test=0', 'Include_pip=1', 'Shortcuts=0',
        ('TargetDir="{0}"' -f $TargetDirectory)
    )
    $Process = Start-Process -FilePath $InstallerPath -ArgumentList $Arguments -Wait -PassThru -NoNewWindow
    if ($Process.ExitCode -notin @(0, 3010)) { throw "Python-Installer fehlgeschlagen (Exitcode $($Process.ExitCode))." }
    $Executable = Join-Path $TargetDirectory 'python.exe'
    $Info = Get-PythonInfo $Executable
    if (-not $Info -or $Info.version -ne $Version -or $Info.bits -ne 64) {
        throw "Die geprüfte Python-Version $Version x64 ist nach der Installation nicht verfügbar."
    }
    return $Executable
}

function Find-InnoSetupCompiler {
    $Candidates = @(
        (Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 7\ISCC.exe'),
        (Join-Path $env:ProgramFiles 'Inno Setup 7\ISCC.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 7\ISCC.exe'),
        (Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe'),
        (Join-Path $env:ProgramFiles 'Inno Setup 6\ISCC.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Inno Setup 6\ISCC.exe')
    )
    foreach ($Candidate in $Candidates) {
        if ($Candidate -and (Test-Path -LiteralPath $Candidate -PathType Leaf)) { return $Candidate }
    }
    $Command = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($Command) { return $Command.Source }
    throw 'Inno Setup 6 oder 7 (ISCC.exe) wurde nicht gefunden. Bitte installiere Inno Setup 6/7 oder nutze den Windows-Build-Workflow.'
}

try {
    if (-not (Test-Path -LiteralPath (Join-Path $ProjectRoot 'assets\app.ico'))) { throw 'App-Icon assets\app.ico fehlt.' }
    if (-not (Test-Path -LiteralPath (Join-Path $ProjectRoot 'tracker\gui\main_window.py'))) { throw 'Desktop-Oberfläche fehlt.' }
    if (-not (Test-Path -LiteralPath $Requirements)) { throw "Build-Abhängigkeiten fehlen: $Requirements" }

    $Versions = Get-Content -LiteralPath $VersionFile -Raw -Encoding UTF8 | ConvertFrom-Json
    $Version = [string]$Versions.setup_version
    if ($Version -ne '1.4.2') { throw "Versionsabweichung: Buildskript/Desktop erwarten v1.4.2, versions.json enthält $Version." }
    if ($Versions.target_architecture -ne 'x64') { throw 'Der Desktop-Installer ist derzeit nur für Windows x64 eingerichtet.' }

    try {
        $Lock = [System.IO.File]::Open($LockPath, [System.IO.FileMode]::OpenOrCreate, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::None)
    } catch {
        throw 'Ein anderer Whatnot-Desktop-Build läuft bereits; beende ihn zuerst.'
    }

    $WorkDir = Join-Path $env:TEMP ('whatnot-desktop-' + [guid]::NewGuid().ToString('N'))
    $null = New-Item -ItemType Directory -Path $WorkDir -Force
    if (Test-Path -LiteralPath $BuildDir) { throw "Build-Ordner existiert bereits; er wurde nicht verändert: $BuildDir" }
    if (Test-Path -LiteralPath $RuntimeStage) { throw "Temporärer OCR-Build-Ordner existiert bereits; er wurde nicht verändert: $RuntimeStage" }

    $PythonInstaller = Join-Path $WorkDir 'python-installer.exe'
    $PythonTarget = Join-Path $WorkDir 'python'
    $Python = Find-OrInstallPython -Version ([string]$Versions.python.version) -InstallerPath $PythonInstaller -TargetDirectory $PythonTarget -PythonManifest $Versions.python

    $BuildVenv = Join-Path $WorkDir 'build-venv'
    & $Python -m venv $BuildVenv
    if ($LASTEXITCODE -ne 0) { throw 'Die isolierte Python-Build-Umgebung konnte nicht erstellt werden.' }
    $BuildPython = Join-Path $BuildVenv 'Scripts\python.exe'

    Write-Host 'Installiere exakt gepinnte Windows-Build-Abhängigkeiten.'
    & $BuildPython -m pip --disable-pip-version-check install --only-binary=:all: --require-hashes --no-input -r $Requirements
    if ($LASTEXITCODE -ne 0) { throw 'Die Windows-Build-Abhängigkeiten konnten nicht installiert werden.' }

    if (-not $SkipTests) {
        Write-Host 'Führe alle Unit- und GUI-Smoke-Tests aus.'
        $OldQtPlatform = $env:QT_QPA_PLATFORM
        $env:QT_QPA_PLATFORM = 'offscreen'
        Push-Location $ProjectRoot
        try {
            & $BuildPython -m unittest discover -s tests -v
            if ($LASTEXITCODE -ne 0) { throw 'Die Testsuite ist fehlgeschlagen; das Setup wurde nicht erzeugt.' }
        } finally {
            Pop-Location
            $env:QT_QPA_PLATFORM = $OldQtPlatform
        }
    }

    $RuntimeStageCreated = $true
    $TesseractDir = Join-Path $RuntimeStage 'tesseract'
    $TessdataDir = Join-Path $TesseractDir 'tessdata'
    $null = New-Item -ItemType Directory -Path $TessdataDir -Force
    $TesseractInstaller = Join-Path $WorkDir 'tesseract-installer.exe'
    Invoke-VerifiedDownload -Url $Versions.tesseract.url -Destination $TesseractInstaller -ExpectedSha256 $Versions.tesseract.sha256 -Label "Tesseract $($Versions.tesseract.version) x64"

    Write-Host 'Installiere Tesseract in einen temporären, app-lokalen Ordner.'
    $TesseractArguments = @('/S', ('/D={0}' -f $TesseractDir))
    $TesseractProcess = Start-Process -FilePath $TesseractInstaller -ArgumentList $TesseractArguments -Wait -PassThru -NoNewWindow
    if ($TesseractProcess.ExitCode -ne 0) { throw "Tesseract-Installation fehlgeschlagen (Exitcode $($TesseractProcess.ExitCode))." }

    $TesseractExecutable = Get-ChildItem -LiteralPath $TesseractDir -Filter 'tesseract.exe' -File -Recurse | Select-Object -First 1
    if (-not $TesseractExecutable) { throw 'Tesseract-Installer hat kein tesseract.exe im temporären Laufzeitordner angelegt.' }
    if ($TesseractExecutable.Directory.FullName -ne $TesseractDir) {
        Get-ChildItem -LiteralPath $TesseractExecutable.Directory.FullName -Force | Copy-Item -Destination $TesseractDir -Recurse -Force
    }
    $TesseractExecutablePath = Join-Path $TesseractDir 'tesseract.exe'
    if (-not (Test-Path -LiteralPath $TesseractExecutablePath)) { throw 'Die Tesseract-Programmdatei liegt nicht an der erwarteten Stelle.' }

    foreach ($Language in @('deu', 'eng')) {
        $LanguageInfo = $Versions.traineddata.$Language
        $LanguagePath = Join-Path $TessdataDir ($Language + '.traineddata')
        Invoke-VerifiedDownload -Url $LanguageInfo.url -Destination $LanguagePath -ExpectedSha256 $LanguageInfo.sha256 -Label "Tesseract-Sprachmodell $Language"
    }
    $LanguageCheck = & $TesseractExecutablePath --list-langs --tessdata-dir $TessdataDir 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0 -or $LanguageCheck -notmatch 'deu' -or $LanguageCheck -notmatch 'eng') {
        throw 'Die gebündelten Tesseract-Sprachmodelle konnten nicht erfolgreich geprüft werden.'
    }

    $InnoCompiler = Find-InnoSetupCompiler
    $null = New-Item -ItemType Directory -Path $DistDir -Force

    $PyInstallerWork = Join-Path $WorkDir 'pyinstaller-work'
    Write-Host 'Erstelle die Desktop-Anwendung mit PyInstaller.'
    Push-Location $ProjectRoot
    try {
        $BuildDirCreated = $true
        & $BuildPython -m PyInstaller --noconfirm --clean --distpath $BuildDir --workpath $PyInstallerWork $SpecFile
        if ($LASTEXITCODE -ne 0) { throw 'Der PyInstaller-Build ist fehlgeschlagen.' }
    } finally { Pop-Location }

    $AppExe = Join-Path $BuildDir 'WhatnotStreamTracker\WhatnotStreamTracker.exe'
    if (-not (Test-Path -LiteralPath $AppExe -PathType Leaf)) { throw "Die Desktop-Anwendung wurde nicht erstellt: $AppExe" }
    if ((Get-Item -LiteralPath $AppExe).Length -lt 1MB) { throw 'Die erstellte Desktop-Anwendung ist unerwartet klein.' }

    $BaseName = "Whatnot-Stream-Tracker-v$Version-Setup"
    $FinalPath = Join-Path $DistDir ($BaseName + '.exe')
    $TemporaryBaseName = '.Whatnot-Stream-Tracker-' + [guid]::NewGuid().ToString('N')
    $TemporaryPath = Join-Path $DistDir ($TemporaryBaseName + '.exe')
    $BackupPath = $FinalPath + '.' + [guid]::NewGuid().ToString('N') + '.bak'

    Write-Host 'Kompiliere den eigenständigen Windows-Installer.'
    & $InnoCompiler '/Qp' ("/O{0}" -f $DistDir) ("/F{0}" -f $TemporaryBaseName) $IssFile
    if ($LASTEXITCODE -ne 0) { throw 'Inno Setup meldet einen Compilerfehler.' }
    if (-not (Test-Path -LiteralPath $TemporaryPath -PathType Leaf)) { throw 'Der temporäre Installer wurde nicht erstellt.' }
    if ((Get-Item -LiteralPath $TemporaryPath).Length -lt 10MB) { throw 'Der Installer ist unerwartet klein; ein vorhandener Installer bleibt unverändert.' }

    $OutputHash = Get-Sha256 $TemporaryPath
    if (Test-Path -LiteralPath $FinalPath) { Move-Item -LiteralPath $FinalPath -Destination $BackupPath }
    try {
        Move-Item -LiteralPath $TemporaryPath -Destination $FinalPath
        if ((Get-Sha256 $FinalPath) -ne $OutputHash) { throw 'SHA-256 des veröffentlichten Installers stimmt nicht mit dem Build überein.' }
        if (Test-Path -LiteralPath $BackupPath) { Remove-Item -LiteralPath $BackupPath -Force }
    } catch {
        if (Test-Path -LiteralPath $FinalPath) { Remove-Item -LiteralPath $FinalPath -Force }
        if (Test-Path -LiteralPath $BackupPath) { Move-Item -LiteralPath $BackupPath -Destination $FinalPath }
        throw
    }

    $OutputSetup = $FinalPath
    Write-Host "`nSetup erfolgreich erstellt:" -ForegroundColor Green
    Write-Host "  $OutputSetup"
    Write-Host "  SHA-256: $OutputHash"
    Write-Host '  Kein separates Python oder Tesseract ist auf dem Ziel-PC erforderlich.'
} finally {
    if ($RuntimeStageCreated -and (Test-Path -LiteralPath $RuntimeStage)) {
        Remove-Item -LiteralPath $RuntimeStage -Recurse -Force -ErrorAction SilentlyContinue
    }
    if ($BuildDirCreated -and -not $KeepWorkDir -and (Test-Path -LiteralPath $BuildDir)) {
        Remove-Item -LiteralPath $BuildDir -Recurse -Force -ErrorAction SilentlyContinue
    }
    if (-not $KeepWorkDir -and $WorkDir -and (Test-Path -LiteralPath $WorkDir)) {
        Remove-Item -LiteralPath $WorkDir -Recurse -Force -ErrorAction SilentlyContinue
    }
    if ($Lock) {
        $Lock.Dispose()
        Remove-Item -LiteralPath $LockPath -Force -ErrorAction SilentlyContinue
    }
}
