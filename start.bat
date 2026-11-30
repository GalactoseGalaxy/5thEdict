@echo off
rem Starts the 5thEdict website and opens it in your browser.
rem Close this window (or press Ctrl+C) to stop the server.
cd /d "%~dp0"
title 5thEdict server

if not exist ".venv\Scripts\activate.bat" (
  echo Can't find the Python environment ^(.venv^) in %cd%.
  echo Set it up first: python -m venv .venv, then pip install -r requirements.txt
  pause
  exit /b 1
)
call ".venv\Scripts\activate.bat"

rem Open the page after a short delay so the server has time to start.
start "" /b cmd /c "timeout /t 3 /nobreak >nul & start "" http://127.0.0.1:8000"

echo Starting 5thEdict at http://127.0.0.1:8000  (close this window to stop it)
uvicorn edict.api:app --reload
echo.
echo The server stopped. If there's an error above, copy it to Claude.
pause
