@echo off
cd /d "%~dp0"
echo Installing Hippo Mass Downloader Web...
echo.
if not exist ".venv\Scripts\python.exe" (
  py -3.11 -m venv .venv
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo Install failed.
  pause
  exit /b 1
)
echo.
echo Starting web app...
".venv\Scripts\python.exe" web_app.py
pause
