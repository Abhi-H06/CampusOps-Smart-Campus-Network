@echo off
setlocal
cd /d "%~dp0"
echo CampusOps 7.0 - Encrypted Recovery
if "%~1"=="" (
  echo Drag a .co7bak file onto RESTORE_WINDOWS.bat or run:
  echo   .\RESTORE_WINDOWS.bat "backups\your-backup.co7bak"
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo Run START_HERE_WINDOWS.bat first to install requirements.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m ops.manage restore "%~1"
pause
