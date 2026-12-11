@echo off
cd /d "%~dp0"
set "PYTHONNOUSERSITE=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "TEMP=%~dp0runtime\temp"
set "TMP=%TEMP%"
if not exist "%~dp0runtime\venv\Scripts\python.exe" (
  echo Run setup.cmd first.
  pause
  exit /b 1
)
"%~dp0runtime\venv\Scripts\python.exe" "%~dp0app.py"
if errorlevel 1 pause
