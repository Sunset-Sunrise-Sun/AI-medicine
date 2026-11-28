@echo off
REM Install frontend dependencies and build the production bundle into frontend\dist.
cd /d "%~dp0..\frontend"
call npm install --no-audit --no-fund
if errorlevel 1 exit /b 1
call npm run build
