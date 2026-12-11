@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup-seethrough.ps1"
if errorlevel 1 (echo Setup failed. & pause & exit /b 1)
pause
