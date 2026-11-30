@echo off
REM ============================================================================
REM  Academic Paper Finder & Downloader - Windows Stop Script
REM  Author / Creator: Hamid Yarali (حمید یارعلی)
REM ============================================================================
setlocal enabledelayedexpansion

set "SCRIPT_DIR=%~dp0"
pushd "%SCRIPT_DIR%.."
set "ROOT_DIR=%CD%"
popd

set "PID_FILE=%ROOT_DIR%\.run.pid"

echo ============================================================
echo  Academic Paper Finder ^& Downloader - Stop
echo  Created by Hamid Yarali ^(حمید یارعلی^)
echo ============================================================
echo.

if not exist "%PID_FILE%" (
    echo [INFO] No .run.pid file found. The application may not be running
    echo        ^(or was started outside of run_windows.bat^).
    goto :done
)

set /p TARGET_PID=<"%PID_FILE%"

if "%TARGET_PID%"=="" (
    echo [WARN] .run.pid file is empty. Nothing to stop.
    del "%PID_FILE%" >nul 2>&1
    goto :done
)

tasklist /fi "PID eq %TARGET_PID%" | findstr "%TARGET_PID%" >nul 2>&1
if errorlevel 1 (
    echo [INFO] Process %TARGET_PID% is not running. Cleaning up stale PID file.
    del "%PID_FILE%" >nul 2>&1
    goto :done
)

echo [INFO] Stopping process %TARGET_PID% ...
taskkill /PID %TARGET_PID% /T /F >nul 2>&1
if errorlevel 1 (
    echo [FAILED] Could not stop process %TARGET_PID%. It may require administrator rights.
    goto :fail
)

del "%PID_FILE%" >nul 2>&1
echo [OK] Application stopped.

:done
echo.
echo ============================================================
echo  Done.
echo ============================================================
endlocal
exit /b 0

:fail
endlocal
exit /b 1
