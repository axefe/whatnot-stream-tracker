"""Start the verified Inno Setup update and relaunch the app after success."""
from __future__ import annotations

import base64
from pathlib import Path

from PySide6.QtCore import QProcess


def _powershell_literal(value: str | Path) -> str:
    """Quote a path as a PowerShell single-quoted string literal."""
    return "'" + str(value).replace("'", "''") + "'"


def build_update_script(setup_path: str | Path, app_path: str | Path) -> str:
    """Return a PowerShell helper that installs silently, then restarts the app."""
    setup = _powershell_literal(setup_path)
    app = _powershell_literal(app_path)
    return f"""$ErrorActionPreference = 'Stop'
$setup = {setup}
$app = {app}
$installed = $false
try {{
    Start-Sleep -Milliseconds 1200
    $process = Start-Process -FilePath $setup -ArgumentList @('/SILENT','/SUPPRESSMSGBOXES','/NORESTART') -PassThru -Wait -WindowStyle Normal
    if ($process.ExitCode -ne 0) {{ throw ('Setup returned exit code {0}.' -f $process.ExitCode) }}
    $installed = $true
}} catch {{
    try {{
        Add-Type -AssemblyName System.Windows.Forms
        $message = ('Das Update konnte nicht abgeschlossen werden: {0}' -f $_.Exception.Message) + [Environment]::NewLine + [Environment]::NewLine + ('Die geprüfte Setup-Datei bleibt hier erhalten: {0}' -f $setup)
        [void][System.Windows.Forms.MessageBox]::Show($message, 'Whatnot Stream Tracker', [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Error)
    }} catch {{ }}
}}
if ($installed) {{
    try {{
        Start-Process -FilePath $app
    }} catch {{
        try {{
            Add-Type -AssemblyName System.Windows.Forms
            [void][System.Windows.Forms.MessageBox]::Show(('Das Update wurde installiert, aber die App konnte nicht automatisch neu gestartet werden. Starte sie hier: {0}' -f $app), 'Whatnot Stream Tracker', [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Warning)
        }} catch {{ }}
    }} finally {{
        Remove-Item -LiteralPath $setup -Force -ErrorAction SilentlyContinue
    }}
}}
"""


def start_update_helper(setup_path: str | Path, app_path: str | Path) -> bool:
    """Launch the update helper detached from the app process."""
    script = build_update_script(setup_path, app_path)
    encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    result = QProcess.startDetached(
        "powershell.exe",
        [
            "-NoLogo",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-WindowStyle",
            "Hidden",
            "-EncodedCommand",
            encoded,
        ],
    )
    return bool(result[0] if isinstance(result, tuple) else result)
