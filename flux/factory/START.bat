@echo off
setlocal
cd /d "%~dp0"
for %%I in ("%~dp0..\..") do set "FLUX_TITAN_DATA=%%~fI\TITAN-DATA"
set "TEMP=%FLUX_TITAN_DATA%\temp"
set "TMP=%TEMP%"
set PYTHONUTF8=1
if not exist "%TEMP%" mkdir "%TEMP%"
if not exist "%TEMP%" exit /b 1
py -3.12 factory.py --progressive --watch
pause
