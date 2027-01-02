@echo off
setlocal
cd /d "%~dp0"
REM Do not create a second data directory or overwrite FLUX_TITAN_DATA.
py -3.12 -E -s -S -B supervisor.py %*
set "EXIT_CODE=%ERRORLEVEL%"
pause
exit /b %EXIT_CODE%
