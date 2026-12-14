@echo off
setlocal
cd /d "%~dp0"


where python >nul 2>nul
if not errorlevel 1 goto have_python
where py >nul 2>nul
if not errorlevel 1 goto have_python
goto no_python

:have_python
where pythonw >nul 2>nul
if not errorlevel 1 goto use_pythonw

where python >nul 2>nul
if errorlevel 1 goto no_python

python _boot\run.py --no-console %*
exit /b %errorlevel%

:use_pythonw
start "" pythonw _boot\run.py --no-console %*
exit /b 0

:no_python
echo.
echo Python was not found.
echo Install Python 3.10 or newer from the official download page.
echo During setup, enable "Add python.exe to PATH".
echo.
start "" "https://www.python.org/downloads/windows/"
echo Opening the Python download page...
pause
exit /b 1
