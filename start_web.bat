@echo off
cd /d "%~dp0"
echo Starting Hippo Mass Downloader Web...
echo.
if not exist ".venv\Scripts\python.exe" (
  echo Python environment not found. Please run install first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" web_app.py
echo.
echo Server stopped.
pause
