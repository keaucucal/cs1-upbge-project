@echo off
setlocal
cd /d "%~dp0.."

echo ============================================================
echo   Delta Building Horror Game - Eye Tracker Setup (.eye_venv)
echo ============================================================

set "PY_CMD="
py -3.12 -c "import sys" >nul 2>nul && set "PY_CMD=py -3.12"
if not defined PY_CMD (py -3.11 -c "import sys" >nul 2>nul && set "PY_CMD=py -3.11")
if not defined PY_CMD (where python >nul 2>nul && set "PY_CMD=python")
if not defined PY_CMD (
    echo [ERROR] Python 3.11 or 3.12 not found.
    echo Please install Python 3.12 from https://www.python.org/downloads/ and check "Add Python to PATH".
    pause
    exit /b 1
)

if not exist ".eye_venv\Scripts\python.exe" (
    echo [1/3] Creating virtual environment .eye_venv using %PY_CMD% ...
    %PY_CMD% -m venv ".eye_venv"
    if errorlevel 1 (
        echo [ERROR] Failed to create .eye_venv.
        pause
        exit /b 1
    )
) else (
    echo [1/3] .eye_venv already exists.
)

echo [2/3] Installing opencv-python and mediapipe ...
".eye_venv\Scripts\python.exe" -m pip install --upgrade opencv-python mediapipe
if errorlevel 1 (
    echo [ERROR] pip install failed. Please check your internet connection.
    pause
    exit /b 1
)

if not exist "scripts\models" mkdir "scripts\models"
if not exist "scripts\models\face_landmarker.task" (
    echo [3/3] Downloading MediaPipe face_landmarker.task ...
    powershell -NoProfile -Command "Invoke-WebRequest -Uri 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task' -OutFile 'scripts\models\face_landmarker.task'"
) else (
    echo [3/3] Model scripts\models\face_landmarker.task already present.
)

echo.
echo [SUCCESS] Eye tracker setup complete!
echo You can now open the .blend in UPBGE 0.50 and press P to play.
echo Hotkeys in game: F9 (preview window), [ / ] (sensitivity), hold B (simulate eyes closed).
pause
endlocal
