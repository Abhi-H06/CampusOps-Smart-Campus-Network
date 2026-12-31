@echo off
setlocal
cd /d "%~dp0"
echo CampusOps 7.0 - Optional Phase 6 data import (only BEFORE starting Phase 7)
if "%~1"=="" (
  echo Example: .\IMPORT_PHASE6_WINDOWS.bat "C:\Users\YourName\Downloads\SmartCampus-Network-Phase6"
  echo Close BOTH servers before running this command.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo Run START_HERE_WINDOWS.bat once to install requirements, then STOP it with Ctrl+C.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m ops.manage import-phase6 "%~1"
pause
