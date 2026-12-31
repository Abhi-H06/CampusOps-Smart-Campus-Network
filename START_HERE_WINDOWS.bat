@echo off
setlocal
cd /d "%~dp0"
title CampusOps 7.0 - Smart Campus Network
color 0B
echo.
echo  ===============================================================
echo    CAMPUSOPS 7.0 - SMART CAMPUS NETWORK
echo    Real PC telemetry + ML anomaly scores + authenticated access
echo  ===============================================================
echo.
if not exist ".venv\Scripts\python.exe" (
  echo [1/3] Creating an isolated Python environment...
  py -3.12 -m venv .venv 2>nul
  if not exist ".venv\Scripts\python.exe" py -3 -m venv .venv 2>nul
  if not exist ".venv\Scripts\python.exe" python -m venv .venv 2>nul
  if not exist ".venv\Scripts\python.exe" goto PYTHON_ERROR
) else (
  echo [1/3] Local Python environment found.
)
echo [2/3] Checking FastAPI, Uvicorn, psutil, NumPy, scikit-learn, cryptography...
".venv\Scripts\python.exe" -c "import fastapi,uvicorn,psutil,numpy,sklearn,cryptography" >nul 2>&1
if errorlevel 1 (
  echo Installing project requirements. Internet is needed on first setup.
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto INSTALL_ERROR
)
echo [3/3] Starting local CampusOps 7.0 server...
echo.
echo The server automatically selects an available port from 8001 to 8010.
echo Open the exact URL printed below if Chrome does not start automatically.
echo First run: create your own administrator username and password.
echo Keep this terminal open. Press Ctrl+C to stop.
echo.
".venv\Scripts\python.exe" start.py
echo.
echo Server stopped.
pause
exit /b 0
:PYTHON_ERROR
echo ERROR: Python is missing or virtual environment setup failed.
echo Python 3.12 is recommended. Install it and retry.
pause
exit /b 1
:INSTALL_ERROR
echo ERROR: The Python dependencies could not be installed.
echo Verify your internet connection. Python 3.12 is recommended.
pause
exit /b 1
