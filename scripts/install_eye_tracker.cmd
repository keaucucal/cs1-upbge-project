@echo off
setlocal
cd /d "%~dp0.."
if not exist "artifacts" mkdir "artifacts"
set "PY_CMD="
py -3.12 -c "import sys,struct;sys.exit(not (sys.version_info[:2]==(3,12) and struct.calcsize('P')==8))" >nul 2>nul && set "PY_CMD=py -3.12"
if not defined PY_CMD (py -3.11 -c "import sys,struct;sys.exit(not (sys.version_info[:2]==(3,11) and struct.calcsize('P')==8))" >nul 2>nul && set "PY_CMD=py -3.11")
if not defined PY_CMD (python -c "import sys,struct;sys.exit(not (sys.version_info[:2] in ((3,11),(3,12)) and struct.calcsize('P')==8))" >nul 2>nul && set "PY_CMD=python")
if not defined PY_CMD (
    echo [ERROR] Install 64-bit Python 3.11 or 3.12 before running this installer.
    pause
    exit /b 1
)
if not exist ".eye_venv\Scripts\python.exe" (
    %PY_CMD% -m venv ".eye_venv"
    if errorlevel 1 goto failed
)
".eye_venv\Scripts\python.exe" -c "import sys,struct;print(sys.executable);print(sys.version);sys.exit(not (sys.version_info[:2] in ((3,11),(3,12)) and struct.calcsize('P')==8))" > "artifacts\install-camera.log" 2>&1
if errorlevel 1 goto failed
echo Installing camera dependencies. Internet access is required.
".eye_venv\Scripts\python.exe" -m pip install --upgrade opencv-python mediapipe >> "artifacts\install-camera.log" 2>&1
if errorlevel 1 goto failed
".eye_venv\Scripts\python.exe" -m pip freeze > "artifacts\camera-packages.txt"
if errorlevel 1 goto failed
".eye_venv\Scripts\python.exe" "scripts\camera_preflight.py"
if errorlevel 1 goto failed
echo [SUCCESS] Dependencies and packaged assets checked; physical webcam is NOT yet tested.
echo Open artifacts\ghost-escape.blend in UPBGE 0.50 and press P.
echo Explicitly select camera mode. Fault: R reconnect, M menu. No automatic fallback.
echo Keep artifacts\camera-environment.json and camera-packages.txt for acceptance.
pause
exit /b 0
:failed
echo [ERROR] Setup failed. See artifacts\install-camera.log and camera-environment.json if present.
type "artifacts\install-camera.log"
pause
exit /b 1
