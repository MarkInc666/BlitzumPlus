@echo off
setlocal
cd /d "%~dp0"
title Blitzum Plus - Setup
set "MODE=%~1"
echo.
echo === Blitzum Plus setup ===
echo Setup installs Python dependencies in this game's folder only.
echo Internet is needed the first time.
echo.
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import sys,struct;assert sys.version_info >= (3,12) and struct.calcsize('P') == 8" >nul 2>&1
    if errorlevel 1 goto brokenvenv
    goto dependencies
)

rem Prefer a compatible installed 64-bit Python.
for %%V in (3.13 3.12 3.14 3.15) do (
    py -%%V -c "import struct;assert struct.calcsize('P') == 8" >nul 2>&1
    if not errorlevel 1 (
        py -%%V -m venv ".venv"
        if errorlevel 1 goto failed
        goto dependencies
    )
)
where python >nul 2>&1
if not errorlevel 1 (
    python -c "import sys,struct;assert (3,12) <= sys.version_info[:2] <= (3,15) and struct.calcsize('P') == 8" >nul 2>&1
    if not errorlevel 1 (
        python -m venv ".venv"
        if errorlevel 1 goto failed
        goto dependencies
    )
)

echo No supported 64-bit Python was found.
if /I "%MODE%"=="--ci" goto manual
where winget >nul 2>&1
if errorlevel 1 goto manual
choice /C YN /N /M "Install Python 3.13 from Microsoft's winget package source now? [Y/N] "
if errorlevel 2 goto manual
if not errorlevel 1 goto manual
winget install --id Python.Python.3.13 --exact --source winget --scope user --architecture x64
if errorlevel 1 goto manual
echo.
echo Python installation finished. Close this window and run setup again.
goto needs_python

:dependencies
echo Installing the tested Pygame version...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --only-binary=:all: -r requirements-testers.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -c "import pygame; print('Pygame',pygame.version.ver,'ready')"
if errorlevel 1 goto failed
echo.
echo Setup complete. Double-click run.bat to play.
if /I "%MODE%"=="--launcher" exit /b 0
if /I "%MODE%"=="--ci" exit /b 0
pause
exit /b 0

:manual
echo.
echo Install the official 64-bit Python 3.13 from:
echo https://www.python.org/downloads/windows/
echo Then run setup.bat again.
:needs_python
if /I "%MODE%"=="--launcher" exit /b 2
if /I "%MODE%"=="--ci" exit /b 2
pause
exit /b 2

:brokenvenv
echo The existing .venv folder is from an incompatible or moved Python install.
echo Rename that specific folder to .venv-old, then rerun setup.
echo Your settings.json and score files should remain untouched.
goto failed

:failed
echo.
echo Setup did not finish. Review the error above.
if /I "%MODE%"=="--launcher" exit /b 1
if /I "%MODE%"=="--ci" exit /b 1
pause
exit /b 1
