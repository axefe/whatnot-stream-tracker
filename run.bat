@echo off
setlocal
cd /d "%~dp0"
set "PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist "%PYTHON%" set "PYTHON=python"
set "COMMAND=%*"
if not defined COMMAND set "COMMAND=run"
"%PYTHON%" stream_tracker.py --config "%~dp0config.json" %COMMAND%
if errorlevel 1 pause
endlocal
