@echo off
cd /d "%~dp0"
set HF_HUB_OFFLINE=1
set TRANSFORMERS_OFFLINE=1
set HF_HUB_DISABLE_TELEMETRY=1
set CACTUS_TELEMETRY=0
set NEEDLE_TELEMETRY=0
set DO_NOT_TRACK=1
start "" "%~dp0.venv\Scripts\pythonw.exe" "%~dp0main.py"
