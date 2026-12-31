@echo off
setlocal
cd /d "%~dp0"
echo CAMPUSOPS 7.0 - RUNNING AUTOMATED TESTS
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m unittest discover -s tests -v
) else (
  py -3.12 -m unittest discover -s tests -v
  if errorlevel 1 py -3 -m unittest discover -s tests -v
)
echo.
echo Test run finished. Review PASS / FAIL above.
pause
