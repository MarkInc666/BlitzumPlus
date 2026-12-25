@echo off
setlocal
cd /d "%~dp0"
title Blitzum Plus
if not exist ".venv\Scripts\python.exe" goto setup
".venv\Scripts\python.exe" -c "import pygame" >nul 2>&1
if errorlevel 1 goto setup
goto launch
:setup
call setup.bat --launcher
if errorlevel 1 goto failed
:launch
".venv\Scripts\python.exe" main.py %*
if errorlevel 1 goto failed
exit /b 0
:failed
echo.
echo Unable to launch the game. Review the message above.
pause
exit /b 1
