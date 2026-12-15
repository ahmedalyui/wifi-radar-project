@echo off
rem WiFi Radar - start menu for Windows. Double-click this file.
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo WiFi Radar is not set up yet on this PC. Running the setup first...
  call SETUP_WINDOWS.bat
  if not exist ".venv\Scripts\python.exe" exit /b 1
)
".venv\Scripts\python.exe" menu.py
