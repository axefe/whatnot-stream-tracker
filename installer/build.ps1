[CmdletBinding()]
param(
    [string]$CompilerPath
)

$ErrorActionPreference = 'Stop'
$InstallerDir = $PSScriptRoot
$ProjectDir = Split-Path -Parent $InstallerDir
$SetupScript = Join-Path $InstallerDir 'Setup.iss'

if (-not $CompilerPath) {
    $command = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if ($command) { $CompilerPath = $command.Source }
}
if (-not $CompilerPath) {
    $candidates = @(
        (Join-Path $env:ProgramFiles 'Inno Setup 6\ISCC.exe'),
        (Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe')
    )
    $CompilerPath = $candidates | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
}

if (-not $CompilerPath -or -not (Test-Path -LiteralPath $CompilerPath)) {
    throw 'Inno Setup 6 ISCC.exe wurde nicht gefunden. Bitte den Inno-Setup-Compiler installieren oder -CompilerPath angeben.'
}
if (-not (Test-Path -LiteralPath $SetupScript)) {
    throw "Installer-Skript fehlt: $SetupScript"
}

Push-Location $InstallerDir
try {
    & $CompilerPath '/Qp' 'Setup.iss'
    if ($LASTEXITCODE -ne 0) {
        throw "Inno Setup Compiler wurde mit Exitcode $LASTEXITCODE beendet."
    }
}
finally {
    Pop-Location
}

$OutputPath = Join-Path $ProjectDir 'dist\Whatnot-Stream-Tracker-Setup-v1.0.0.exe'
if (-not (Test-Path -LiteralPath $OutputPath)) {
    throw "ISCC meldete Erfolg, aber die Setup-Datei fehlt: $OutputPath"
}
Write-Host "Setup erstellt: $OutputPath"
