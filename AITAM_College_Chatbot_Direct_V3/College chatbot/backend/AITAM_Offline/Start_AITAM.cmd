@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PY="
for %%P in ("." ".." "..\.." "..\..\.." "..\backend" "..\..\backend" "..\..\..\backend") do if not defined PY if exist "%%~fP\voice_assistant\.venv\Scripts\python.exe" set "PY=%%~fP\voice_assistant\.venv\Scripts\python.exe"
if not defined PY (
 echo Place the extracted AITAM_Offline folder inside your existing backend folder.
 pause
 exit /b 1
)
"%PY%" -B "%~dp0start.py" %*
if errorlevel 1 pause
endlocal
