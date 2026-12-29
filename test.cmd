@echo off
setlocal
cd /d "%~dp0"
echo Testing. Please wait...
if exist "live-test.txt" copy /y "live-test.txt" "previous-test.txt" >nul
> "live-test.txt" echo Started %DATE% %TIME%
".venv\Scripts\python.exe" -u -B router.py --test >> "live-test.txt" 2>&1
set "rc=%errorlevel%"
>> "live-test.txt" echo Exit code %rc%
type "live-test.txt"
pause
exit /b %rc%

