@echo off
title DOMUS PC Host - One-Click Installer
color 0B
echo.
echo  =========================================================
echo    DOMUS - Isometric Spatial PC Remote Installer
echo  =========================================================
echo.

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Python 3 is not installed or not in PATH.
    echo Please install Python 3.10+ from https://www.python.org/downloads/
    echo Make sure to check "Add Python to PATH" during installation.
    pause
    exit /b 1
)

echo [1/4] Creating isolated Python virtual environment...
python -m venv "%~dp0.venv"

echo [2/4] Installing Domus Host dependencies...
"%~dp0.venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
"%~dp0.venv\Scripts\pip.exe" install -r "%~dp0pc_host\requirements.txt"

echo [3/4] Allowing Domus local Wi-Fi port 8765 in Windows Firewall...
netsh advfirewall firewall add rule name="Domus Spatial PC Remote" dir=in action=allow protocol=TCP localport=8765 >nul 2>nul

echo [4/4] Creating Desktop Shortcut...
powershell -NoProfile -Command "$ws = New-Object -ComObject WScript.Shell; $sc = $ws.CreateShortcut([Environment]::GetFolderPath('Desktop') + '\Domus PC Remote.lnk'); $sc.TargetPath = '%~dp0Launch_Domus_Silent.vbs'; $sc.WorkingDirectory = '%~dp0'; $sc.Description = 'DOMUS Isometric Spatial PC Remote'; $sc.Save()"

echo.
echo  =========================================================
echo    Installation Complete!
echo    Double-click "Domus PC Remote" on your Desktop
echo    or run Launch_Domus_Silent.vbs to start pairing.
echo  =========================================================
echo.
pause
