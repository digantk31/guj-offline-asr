@echo off
setlocal
cd /d "%~dp0"
echo ============================================================
echo   BookWrite Voice - One-Time Offline Setup (Windows)
echo ============================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python was not found in PATH.
    echo Please install Python 3.11 - 3.14 (64-bit) from https://www.python.org/downloads/
    echo Make sure to check "Add python.exe to PATH" during installation.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/4] Creating virtual environment (.venv) ...
    python -m venv ".venv"
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        pause
        exit /b 1
    )
) else (
    echo [1/4] Virtual environment already exists.
)

echo [2/4] Installing Python dependencies ...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Dependency installation failed.
    pause
    exit /b 1
)

echo [3/4] Downloading local offline models (~797 MB total) ...
set HF_HUB_DISABLE_TELEMETRY=1
set CACTUS_TELEMETRY=0
set NEEDLE_TELEMETRY=0
set DO_NOT_TRACK=1
".venv\Scripts\python.exe" setup_models.py
if errorlevel 1 (
    echo [ERROR] Model download failed. Check internet connection and retry.
    pause
    exit /b 1
)

echo [4/4] Running offline smoke test ...
set HF_HUB_OFFLINE=1
set TRANSFORMERS_OFFLINE=1
".venv\Scripts\python.exe" tests\smoke_test.py
if errorlevel 1 (
    echo [WARN] Setup finished, but one or more smoke tests failed. Review output above.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo   Setup complete! You can now disconnect the internet and
echo   double-click "Start BookWrite Voice.bat" anytime.
echo ============================================================
pause
