[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Version,
    [Parameter(Mandatory = $true)][string]$SetupPath,
    [Parameter(Mandatory = $true)][string]$DownloadUrl,
    [Parameter(Mandatory = $true)][string]$OutputPath,
    [string]$ReleaseNotes = ''
)

$ErrorActionPreference = 'Stop'

if ($Version -notmatch '^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$') {
    throw 'Version muss das Format X.Y.Z haben.'
}

try {
    $Uri = [Uri]$DownloadUrl
} catch {
    throw 'DownloadUrl ist keine gültige HTTPS-Adresse.'
}
if (-not $Uri.IsAbsoluteUri -or $Uri.Scheme -ne 'https' -or $Uri.UserInfo -or $Uri.Fragment) {
    throw 'DownloadUrl muss eine absolute HTTPS-Adresse ohne Zugangsdaten oder Fragment sein.'
}
$UrlFileName = [IO.Path]::GetFileName([Uri]::UnescapeDataString($Uri.AbsolutePath))
$ExpectedName = "Whatnot-Stream-Tracker-v$Version-Setup.exe"
if ($UrlFileName -ne $ExpectedName) {
    throw "Die DownloadUrl muss auf $ExpectedName zeigen."
}

$ResolvedSetup = (Resolve-Path -LiteralPath $SetupPath -ErrorAction Stop).Path
if ([IO.Path]::GetFileName($ResolvedSetup) -ne $ExpectedName) {
    throw "Die Setup-Datei muss $ExpectedName heißen."
}
$Setup = Get-Item -LiteralPath $ResolvedSetup
if ($Setup.PSIsContainer -or $Setup.Length -lt 1 -or $Setup.Length -gt 536870912) {
    throw 'Die Setup-Datei ist leer oder größer als die erlaubten 512 MiB.'
}
if ([IO.Path]::GetExtension($ResolvedSetup) -ne '.exe') {
    throw 'SetupPath muss auf eine .exe-Datei zeigen.'
}

$ResolvedOutput = [IO.Path]::GetFullPath($OutputPath)
if ([IO.Path]::GetFullPath($ResolvedSetup) -eq $ResolvedOutput) {
    throw 'OutputPath darf nicht auf die Setup-Datei zeigen.'
}
$Parent = [IO.Path]::GetDirectoryName($ResolvedOutput)
if (-not [IO.Directory]::Exists($Parent)) {
    $null = [IO.Directory]::CreateDirectory($Parent)
}

$Sha256 = (Get-FileHash -LiteralPath $ResolvedSetup -Algorithm SHA256).Hash.ToLowerInvariant()
$Manifest = [ordered]@{
    product = 'whatnot-stream-tracker'
    channel = 'stable'
    platform = 'windows-x64'
    version = $Version
    setup_url = $DownloadUrl
    sha256 = $Sha256
    release_notes = $ReleaseNotes.Substring(0, [Math]::Min(4000, $ReleaseNotes.Length))
}
$Json = $Manifest | ConvertTo-Json -Depth 4
$Encoding = [System.Text.UTF8Encoding]::new($false)
$Stream = $null
$Writer = $null
$CreatedOutput = $false
try {
    $Stream = [System.IO.File]::Open(
        $ResolvedOutput,
        [System.IO.FileMode]::CreateNew,
        [System.IO.FileAccess]::Write,
        [System.IO.FileShare]::None
    )
    $CreatedOutput = $true
    $Writer = [System.IO.StreamWriter]::new($Stream, $Encoding)
    $Writer.WriteLine($Json)
    $Writer.Flush()
} catch {
    if ($Writer) { $Writer.Dispose(); $Writer = $null; $Stream = $null }
    elseif ($Stream) { $Stream.Dispose(); $Stream = $null }
    if ($CreatedOutput -and [IO.File]::Exists($ResolvedOutput)) {
        Remove-Item -LiteralPath $ResolvedOutput -Force -ErrorAction SilentlyContinue
    }
    throw "Manifest konnte nicht erstellt werden: $($_.Exception.Message)"
} finally {
    if ($Writer) { $Writer.Dispose() }
    elseif ($Stream) { $Stream.Dispose() }
}

Write-Host "Manifest erstellt: $ResolvedOutput" -ForegroundColor Green
Write-Host "SHA-256: $Sha256"
