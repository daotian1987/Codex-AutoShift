@echo off
setlocal
cd /d "%~dp0"
echo Benchmark: ten live requests, about 2-5 minutes. Keep this window open.
".venv\Scripts\python.exe" -u -B router.py --benchmark >benchmark-log.txt 2>&1
set "rc=%errorlevel%"
type benchmark-log.txt
echo Exit code %rc% >>benchmark-log.txt
echo Exit code %rc%
pause
exit /b %rc%
