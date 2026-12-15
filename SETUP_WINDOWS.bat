@echo off
rem WiFi Radar - one-click setup for Windows. Double-click this file.
rem It finds Python, creates .venv, installs the packages and runs the self-tests.
setlocal
cd /d "%~dp0"
set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY (
  python --version >nul 2>&1 && set "PY=python"
)
if not defined PY (
  echo.
  echo  Python 3 is not installed on this PC.
  echo   1. Download Python 3.12 from https://www.python.org/downloads/
  echo   2. In the installer TICK "Add python.exe to PATH", then click Install Now.
  echo   3. Double-click SETUP_WINDOWS.bat again.
  echo.
  start "" https://www.python.org/downloads/
  pause
  exit /b 1
)
%PY% setup_env.py %*
echo.
pause
