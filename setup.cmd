@echo off
setlocal
cd /d "%~dp0"
python -c "import sys;sys.exit(sys.version_info[:2] != (3,11))" >nul 2>&1
if errorlevel 1 (
  py -3.11 -m venv .venv || goto fail
) else (
  python -m venv .venv || goto fail
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
".venv\Scripts\python.exe" -B -c "import tkinter, zstandard, router" || goto fail
".venv\Scripts\python.exe" -B check_policy.py || goto fail
echo Ready. Double-click start.cmd.
pause
exit /b 0
:fail
echo Setup failed. Check Python 3.11, py launcher and network.
pause
exit /b 1
