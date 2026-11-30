@echo off
REM Academic Paper Finder & Downloader - double-click helper (Windows)
REM Author / Creator: Hamid Yarali (حمید یارعلی)
REM
REM This just runs "python start.py" for you and keeps the window open
REM no matter what happens, so you can always read every message.

if "%~1"=="" (
    start "Academic Paper Finder & Downloader" cmd /k ""%~f0" KEEP"
    exit /b 0
)

cd /d "%~dp0"
echo ============================================================
echo  Academic Paper Finder ^& Downloader
echo  Created by Hamid Yarali ^(حمید یارعلی^)
echo ============================================================
echo.

where python >nul 2>&1
if errorlevel 1 (
    where python3 >nul 2>&1
    if errorlevel 1 (
        echo [FAILED] Python was not found on PATH.
        echo          Install Python 3.11+ from https://www.python.org/downloads/
        echo          IMPORTANT: during install, check the box "Add Python to PATH".
        echo.
        pause
        exit /b 1
    )
    python3 "%~dp0start.py"
) else (
    python "%~dp0start.py"
)

echo.
echo (window stays open - close it manually when you are done)
pause
