@echo off
REM ============================================================================
REM  Academic Paper Finder & Downloader - Windows Run Script
REM  Author / Creator: Hamid Yarali (حمید یارعلی)
REM ============================================================================
setlocal enabledelayedexpansion

set "SCRIPT_DIR=%~dp0"
pushd "%SCRIPT_DIR%.."
set "ROOT_DIR=%CD%"
popd

set "BACKEND_DIR=%ROOT_DIR%\backend"
set "FRONTEND_DIR=%ROOT_DIR%\frontend"
set "VENV_DIR=%BACKEND_DIR%\.venv"
set "PID_FILE=%ROOT_DIR%\.run.pid"
set "DEFAULT_PORT=8765"
set "PORT=%DEFAULT_PORT%"

echo ============================================================
echo  Academic Paper Finder ^& Downloader - Starting
echo  Created by Hamid Yarali ^(حمید یارعلی^)
echo ============================================================
echo.

REM ---------------------------------------------------------------
REM Step 1: Activate virtual environment
REM ---------------------------------------------------------------
if not exist "%VENV_DIR%\Scripts\activate.bat" (
    echo [FAILED] Virtual environment not found. Run scripts\install_windows.bat first.
    goto :fail
)
call "%VENV_DIR%\Scripts\activate.bat"
echo [OK] Virtual environment activated.

REM ---------------------------------------------------------------
REM Step 2: Verify frontend build exists
REM ---------------------------------------------------------------
if not exist "%FRONTEND_DIR%\dist\index.html" (
    echo [WARN] frontend\dist was not found.
    echo        Please run scripts\install_windows.bat or scripts\update_windows.bat first.
    goto :fail
)
echo [OK] Frontend build found.

REM ---------------------------------------------------------------
REM Step 3: Port conflict detection
REM ---------------------------------------------------------------
echo [INFO] Checking if port %PORT% is available...
set /a TRY_COUNT=0
:port_check
netstat -ano | findstr ":%PORT% " | findstr "LISTENING" >nul 2>&1
if not errorlevel 1 (
    echo [WARN] Port %PORT% is already in use.
    set /a PORT=PORT+1
    set /a TRY_COUNT=TRY_COUNT+1
    if %TRY_COUNT% GEQ 10 (
        echo [FAILED] Could not find a free port after 10 attempts.
        goto :fail
    )
    goto :port_check
)
echo [OK] Using port %PORT%.
if not "%PORT%"=="%DEFAULT_PORT%" (
    echo [NOTE] Default port %DEFAULT_PORT% was busy. The application will use %PORT% instead.
)
echo.

REM ---------------------------------------------------------------
REM Step 4: Start backend server in background
REM ---------------------------------------------------------------
echo [INFO] Starting backend server on http://127.0.0.1:%PORT% ...
pushd "%BACKEND_DIR%"
set "APP_PORT=%PORT%"
start "AcademicPaperFinder-Backend" /min cmd /c "set APP_PORT=%PORT% && python -m uvicorn app.main:app --host 127.0.0.1 --port %PORT% --app-dir "%BACKEND_DIR%" > "%ROOT_DIR%\data\logs\server.log" 2>&1"
popd

REM Find the PID of the newly started python/uvicorn process by window title
timeout /t 2 /nobreak >nul
for /f "tokens=2" %%p in ('tasklist /v /fo csv ^| findstr /i "AcademicPaperFinder-Backend"') do (
    set "RAW_PID=%%~p"
)
if defined RAW_PID (
    echo %RAW_PID%> "%PID_FILE%"
    echo [OK] Backend started with PID %RAW_PID%. Written to .run.pid
) else (
    echo [WARN] Could not determine backend PID automatically.
    echo        Use Task Manager or stop_windows.bat to stop it manually if needed.
)
echo.

REM ---------------------------------------------------------------
REM Step 5: Wait for health endpoint
REM ---------------------------------------------------------------
echo [INFO] Waiting for the server to respond...
set /a WAIT_COUNT=0
:wait_loop
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:%PORT%/api/health' -UseBasicParsing -TimeoutSec 2; exit 0 } catch { exit 1 }" >nul 2>&1
if not errorlevel 1 goto :server_up
set /a WAIT_COUNT=WAIT_COUNT+1
if %WAIT_COUNT% GEQ 30 (
    echo [FAILED] Server did not respond within 60 seconds. Check data\logs\server.log
    goto :fail
)
timeout /t 2 /nobreak >nul
goto :wait_loop

:server_up
echo [OK] Server is responding.
echo.

REM ---------------------------------------------------------------
REM Step 6: Open default browser
REM ---------------------------------------------------------------
echo [INFO] Opening browser at http://127.0.0.1:%PORT% ...
start "" "http://127.0.0.1:%PORT%"
echo.

echo ============================================================
echo  Academic Paper Finder ^& Downloader is running.
echo  URL: http://127.0.0.1:%PORT%
echo  Logs: data\logs\server.log
echo  Run scripts\stop_windows.bat to stop the server.
echo  Created by Hamid Yarali ^(حمید یارعلی^)
echo ============================================================
echo.
echo Tailing server log (press Ctrl+C to stop watching, server keeps running) ...
powershell -NoProfile -Command "Get-Content -Path '%ROOT_DIR%\data\logs\server.log' -Wait -Tail 20" 2>nul

endlocal
exit /b 0

:fail
echo.
echo ============================================================
echo  Failed to start the application. See messages above.
echo ============================================================
endlocal
exit /b 1
