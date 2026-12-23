@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Run setup_assistant.bat first.
    exit /b 1
)
set "HF_HUB_OFFLINE=1"
".venv\Scripts\python.exe" main.py %*
exit /b %errorlevel%
