@echo off
REM Start the local FastAPI backend (serves API + built frontend if present).
cd /d "%~dp0.."
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
