@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo First run START_HERE_WINDOWS.bat to install Python requirements.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m ops.manage doctor
pause
