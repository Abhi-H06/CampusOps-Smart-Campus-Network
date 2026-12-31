@echo off
setlocal
cd /d "%~dp0"
echo CampusOps 7.0 - Encrypted Backup
if not exist ".venv\Scripts\python.exe" (
  echo Please run START_HERE_WINDOWS.bat once before making a backup.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m ops.manage backup
if errorlevel 1 (
  echo Backup failed. See message above.
  pause
  exit /b 1
)
echo.
echo Backups are kept in the backups folder. Passwords are never written to the ZIP.
pause
