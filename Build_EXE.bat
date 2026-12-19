@echo off
title Build Standalone DomusHost.exe
cd /d "%~dp0"
"%~dp0.venv\Scripts\pip.exe" install pyinstaller --quiet
"%~dp0.venv\Scripts\pyinstaller.exe" --noconfirm --windowed --name "DomusHost" --add-data "webapp;webapp" pc_host\main.py
echo.
echo Standalone build finished! Check dist\DomusHost\DomusHost.exe
pause
