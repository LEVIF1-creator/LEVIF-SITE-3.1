@echo off
cd /d "%~dp0"
where py >nul 2>&1 || (echo Installer Python 3.11 ou plus recent & pause & exit /b 1)
py -3 factory.py --build --watch
pause
