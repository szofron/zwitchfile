@echo off
chcp 65001 >nul
cd /d "%~dp0"
where ffmpeg >nul 2>nul || (echo Installing ffmpeg... & winget install -e --id Gyan.FFmpeg & echo Please close this window and open start.bat again. & pause & exit /b)
if not exist .venv\ok2 (
  py -3 -m venv .venv || python -m venv .venv || (echo Please install Python 3.10+ from https://www.python.org/downloads/ & pause & exit /b)
  .venv\Scripts\python -m pip install -r requirements.txt || (echo Install failed & pause & exit /b)
  echo ok> .venv\ok2
)
start "" http://localhost:8765
.venv\Scripts\python server.py
pause
