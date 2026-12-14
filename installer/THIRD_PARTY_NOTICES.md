# Third-party components included with Whatnot Stream Tracker v1.4.2

The Windows installer bundles the packages, Qt/PySide6 runtime, Tesseract executable and OCR language data listed below. Full license text files are installed in the app's `licenses` directory unless otherwise noted. Please retain these notices when redistributing the installer.

## Application Python packages

- **Python 3.14.11** — PSF License. Python runtime components are installed by the official Python installer during the isolated build and bundled by PyInstaller. License text: `Python-PSF-3.14.txt`.
- **PySide6-Essentials / Qt for Python and Qt 6.12.1** — LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only, as declared by the upstream PyPI package; Qt modules are dynamically linked. License text: `LGPL-3.0.txt`. Upstream project: https://code.qt.io/cgit/pyside/pyside-setup.git/
- **PyInstaller** — GPL-2.0-or-later with the PyInstaller bootloader exception. License text: `PyInstaller-COPYING.txt`. Upstream project: https://github.com/pyinstaller/pyinstaller
- **Pillow** — HPND license. License text: `Pillow-LICENSE.txt`. Upstream project: https://github.com/python-pillow/Pillow
- **mss** — MIT license. License text: `mss-MIT.txt`. Upstream project: https://github.com/BoboTiG/python-mss
- **pytesseract** — Apache License 2.0. License text: `pytesseract-Apache-2.0.txt`. Upstream project: https://github.com/madmaze/pytesseract
- **openpyxl** — MIT license. License text: `openpyxl-MIT.txt`. Upstream project: https://foss.heptapod.net/openpyxl/openpyxl
- **packaging, altgraph, pefile and PyInstaller hooks** — bundled where required by the frozen application; see their upstream project metadata and licenses. Apache License 2.0 text is included as `Apache-2.0.txt`.
- **Nunito Sans font** — SIL Open Font License 1.1; the font notice is included in `assets/fonts/OFL-Nunito-Sans.txt`.
- **Nunito font** — SIL Open Font License 1.1; the font notice is included in `assets/fonts/OFL-Nunito.txt`. The v3 desktop UI uses Nunito; the prior Nunito Sans asset remains available for compatibility.

## OCR runtime and language models

- **Tesseract OCR 5.5.3 (Windows x64)** — Apache License 2.0, according to the upstream release. Its upstream setup is downloaded over HTTPS and SHA-256 verified before it is staged in the app. Project: https://github.com/tesseract-ocr/tesseract
- **tessdata_fast German (`deu`) and English (`eng`) language models** — Apache License 2.0; downloads and SHA-256 checksums are recorded in `versions.json`. Project: https://github.com/tesseract-ocr/tessdata_fast

## Qt LGPL distribution note

Qt/PySide6 is included as dynamically linked, replaceable shared libraries; application code does not statically link Qt. The build does not use QtWebEngine. The app package retains the notices and Qt license text. Users can replace compatible dynamically linked Qt libraries in the installation directory. The open-source Qt source corresponding to the packaged version is available from the Qt for Python upstream project listed above.
