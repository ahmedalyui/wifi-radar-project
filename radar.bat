@echo off
rem Run any WiFi Radar script with the project's Python, e.g.
rem    radar.bat wifi_radar.py --sim --demo
rem    radar.bat train_environment.py classroom
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run SETUP_WINDOWS.bat first.
  exit /b 1
)
".venv\Scripts\python.exe" %*
