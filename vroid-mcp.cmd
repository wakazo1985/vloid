@echo off
cd /d "%~dp0engine\VRoid-Character-MCP"
set "PATH=%~dp0runtime\node-v22.16.0-win-x64;%PATH%"
set "TEMP=%~dp0runtime\temp"
set "TMP=%TEMP%"
set "PYTHONNOUSERSITE=1"
if not exist ".venv\Scripts\python.exe" exit /b 1
".venv\Scripts\python.exe" launch.py --lab "%~dp0engine\vroid-lab"
