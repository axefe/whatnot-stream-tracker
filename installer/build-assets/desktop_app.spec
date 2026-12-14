# PyInstaller one-directory build for the Windows desktop application.
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).resolve().parent.parent
ASSETS = ROOT / "assets"
LICENSES = ROOT / "licenses"

hiddenimports = []
for package in ("openpyxl", "mss", "pytesseract", "PIL"):
    hiddenimports.extend(collect_submodules(package))

license_datas = [(str(path), "licenses") for path in sorted(LICENSES.glob("*.txt"))]
license_datas.append((str(ROOT / "installer" / "THIRD_PARTY_NOTICES.txt"), "licenses"))

analysis = Analysis(
    [str(ROOT / "desktop_app.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        (str(ASSETS / "axcards-logo.png"), "assets"),
        (str(ASSETS / "app-icon.png"), "assets"),
        (str(ASSETS / "app.ico"), "assets"),
        (str(ASSETS / "fonts" / "Nunito-Variable.ttf"), "assets/fonts"),
        (str(ASSETS / "fonts" / "OFL-Nunito.txt"), "assets/fonts"),
        (str(ASSETS / "fonts" / "NunitoSans-Variable.ttf"), "assets/fonts"),
        (str(ASSETS / "fonts" / "OFL-Nunito-Sans.txt"), "assets/fonts"),
        *license_datas,
    ],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "PySide6.QtWebEngine",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtPdf",
        "PySide6.QtPdfWidgets",
    ],
    noarchive=False,
    optimize=1,
)

pyz = PYZ(analysis.pure)
exe = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="WhatnotStreamTracker",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ASSETS / "app.ico"),
)
collected = COLLECT(
    exe,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="WhatnotStreamTracker",
)
