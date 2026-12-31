@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
echo ArteryLab - local engineering verification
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
echo [1/13] Python tests
.venv\Scripts\python.exe -m pytest backend imaging research -q
if errorlevel 1 goto failed
echo [2/13] Python dependencies
.venv\Scripts\python.exe -m pip check
if errorlevel 1 goto failed
echo [3/13] Web build
call npm.cmd --prefix web run build
if errorlevel 1 goto failed
echo [4/13] Web browser smoke test
node web/tests/smoke.mjs
if errorlevel 1 goto failed
echo [5/13] Web responsive layout checks
node web/tests/layout.mjs
if errorlevel 1 goto failed
echo [6/13] Web case pipeline and model export
node web/tests/exhibit.mjs
if errorlevel 1 goto failed
echo [7/13] Web atlas continuous motion
node web/tests/atlas-motion.mjs
if errorlevel 1 goto failed
echo [8/13] Web exploratory evidence and candidate toggle
node web/tests/pipeline.mjs
if errorlevel 1 goto failed
echo [9/13] Companion and privacy checks
node web/tests/companion.mjs
if errorlevel 1 goto failed
echo [10/13] Processing dialogs
node web/tests/process-layout.mjs
if errorlevel 1 goto failed
echo [11/13] Mini program offline compilation
node miniprogram/tests/compile.js
if errorlevel 1 goto failed
echo [12/13] Mini program production configuration
node miniprogram/tests/deploy.js
if errorlevel 1 goto failed
echo [13/13] Mini program integration test
.venv\Scripts\python.exe miniprogram/tests/integration.py
if errorlevel 1 goto failed
echo PASS: All thirteen local verification stages completed.
echo This is an engineering validation, not clinical validation.
exit /b 0
:failed
echo FAILED: see output above for the first failure.
exit /b 1

