@echo off
REM One-click local start on Windows: build the frontend if needed, then serve
REM API + frontend on http://127.0.0.1:8000 (no database / Docker / cloud).
setlocal
cd /d "%~dp0"

if not exist "frontend\dist\index.html" (
  echo [1/2] Building frontend ...
  pushd frontend
  call npm install --no-audit --no-fund
  if errorlevel 1 goto :fail
  call npm run build
  if errorlevel 1 goto :fail
  popd
) else (
  echo [1/2] Frontend build found: frontend\dist
)

echo [2/2] Starting local server at http://127.0.0.1:8000
start "" http://127.0.0.1:8000
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
goto :eof

:fail
echo Frontend build failed. See the messages above.
exit /b 1
