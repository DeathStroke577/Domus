@echo off
title DOMUS PC Host
cd /d "%~dp0pc_host"
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" main.py
) else (
    python main.py
)
pause
