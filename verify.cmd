@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
echo ArteryLab - v0.3 release verification
echo Tests use isolated synthetic databases and do not modify the working database.
if not exist ".venv\Scripts\python.exe" (
    echo Missing Python environment. See README.md.
    exit /b 1
)
if not exist "web\node_modules" (
    echo Missing web dependencies. See README.md.
    exit /b 1
)
if not exist "miniprogram\node_modules" (
    echo Missing mini program dependencies. See README.md.
    exit /b 1
)
echo [1/6] Python tests
.venv\Scripts\python.exe -m pytest backend imaging research -q
if errorlevel 1 goto failed
echo [2/6] Python dependencies
.venv\Scripts\python.exe -m pip check
if errorlevel 1 goto failed
echo [3/6] Web build
call npm.cmd --prefix web run build
if errorlevel 1 goto failed
echo [4/6] Web browser smoke test
node web/tests/smoke.mjs
if errorlevel 1 goto failed
echo [5/6] Mini program offline compilation
node miniprogram/tests/compile.js
if errorlevel 1 goto failed
echo [6/6] Mini program integration test
.venv\Scripts\python.exe miniprogram/tests/integration.py
if errorlevel 1 goto failed
echo PASS: All six local verification stages completed.
echo This is an engineering validation, not clinical validation.
exit /b 0
:failed
echo FAILED: see output above for the first failure.
exit /b 1

