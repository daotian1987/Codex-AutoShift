@echo off
setlocal
cd /d "%~dp0"
".venv\Scripts\python.exe" -u -B router.py --enable
set "rc=%errorlevel%"
if not "%rc%"=="0" echo Failed with exit code %rc%.
pause
exit /b %rc%
