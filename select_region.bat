@echo off
setlocal
cd /d "%~dp0"
set "PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist "%PYTHON%" set "PYTHON=python"
"%PYTHON%" stream_tracker.py --config "%~dp0config.json" select-region
if errorlevel 1 pause
endlocal
