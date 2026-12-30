@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv
    if errorlevel 1 goto failed
)
if not exist ".venv\arterylab-ready" (
    .venv\Scripts\python.exe -m pip install --disable-pip-version-check -r requirements.txt
    if errorlevel 1 goto failed
    echo installed > ".venv\arterylab-ready"
)
if not exist web\dist\index.html (
    call npm.cmd --prefix web ci --no-audit --no-fund
    if errorlevel 1 goto failed
    call npm.cmd --prefix web run build
    if errorlevel 1 goto failed
)
echo ArteryLab - http://127.0.0.1:8765
echo Press Ctrl+C to stop.
.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
if errorlevel 1 goto failed
exit /b 0
:failed
echo Startup failed. Check README.md.
pause
exit /b 1
