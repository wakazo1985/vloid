@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup-all.ps1"
if errorlevel 1 (echo Setup failed. See console errors. & pause & exit /b 1)
pause
