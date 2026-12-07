@echo off
echo Starting Hyundai AI Automotive Assistant...
echo Open http://127.0.0.1:8000/ in your browser once started.
cd /d "%~dp0backend"
.\venv\Scripts\uvicorn.exe app.main:app --reload --host 127.0.0.1 --port 8000
pause
