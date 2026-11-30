@echo off
REM ============================================================================
REM  Academic Paper Finder & Downloader - Windows Installer
REM  Author / Creator: Hamid Yarali (حمید یارعلی)
REM ============================================================================
setlocal enabledelayedexpansion

echo ============================================================
echo  Academic Paper Finder ^& Downloader - Windows Installation
echo  Created by Hamid Yarali ^(حمید یارعلی^)
echo ============================================================
echo.

REM Resolve project root (parent of this scripts\ folder)
set "SCRIPT_DIR=%~dp0"
pushd "%SCRIPT_DIR%.."
set "ROOT_DIR=%CD%"
popd

set "BACKEND_DIR=%ROOT_DIR%\backend"
set "FRONTEND_DIR=%ROOT_DIR%\frontend"
set "VENV_DIR=%BACKEND_DIR%\.venv"
set "DATA_DIR=%ROOT_DIR%\data"

REM ---------------------------------------------------------------
REM Step 1: Check Python
REM ---------------------------------------------------------------
echo [1/10] Checking Python installation...
python --version >nul 2>&1
if errorlevel 1 (
    echo [FAILED] Python was not found on PATH.
    echo          Please install Python 3.11 or newer from https://www.python.org/downloads/
    goto :fail
)

for /f "tokens=2" %%v in ('python --version 2^>^&1') do set "PY_VER=%%v"
echo         Found Python %PY_VER%

for /f "tokens=1,2 delims=." %%a in ("%PY_VER%") do (
    set "PY_MAJOR=%%a"
    set "PY_MINOR=%%b"
)
if %PY_MAJOR% LSS 3 (
    echo [FAILED] Python 3.11+ is required. Found %PY_VER%.
    goto :fail
)
if %PY_MAJOR% EQU 3 if %PY_MINOR% LSS 11 (
    echo [FAILED] Python 3.11+ is required. Found %PY_VER%.
    goto :fail
)
echo [OK] Python version is compatible.
echo.

REM ---------------------------------------------------------------
REM Step 2: Check Node.js
REM ---------------------------------------------------------------
echo [2/10] Checking Node.js installation...
node --version >nul 2>&1
if errorlevel 1 (
    echo [FAILED] Node.js was not found on PATH.
    echo          Please install Node.js 18 or newer from https://nodejs.org/
    goto :fail
)
for /f "tokens=1 delims=v" %%v in ('node --version') do set "NODE_RAW=%%v"
echo         Found Node.js v%NODE_RAW%
echo [OK] Node.js is available.
echo.

REM ---------------------------------------------------------------
REM Step 3: Create Python virtual environment
REM ---------------------------------------------------------------
echo [3/10] Creating Python virtual environment in backend\.venv ...
if exist "%VENV_DIR%\Scripts\python.exe" (
    echo         Virtual environment already exists, skipping creation.
) else (
    python -m venv "%VENV_DIR%"
    if errorlevel 1 (
        echo [FAILED] Could not create the virtual environment.
        goto :fail
    )
)
echo [OK] Virtual environment ready.
echo.

REM ---------------------------------------------------------------
REM Step 4: Install backend Python dependencies
REM ---------------------------------------------------------------
echo [4/10] Installing backend Python dependencies...
call "%VENV_DIR%\Scripts\activate.bat"
python -m pip install --upgrade pip >nul
if not exist "%BACKEND_DIR%\requirements.txt" (
    echo [FAILED] backend\requirements.txt was not found.
    goto :fail
)
pip install -r "%BACKEND_DIR%\requirements.txt"
if errorlevel 1 (
    echo [FAILED] Failed to install backend Python dependencies.
    goto :fail
)
echo [OK] Backend dependencies installed.
echo.

REM ---------------------------------------------------------------
REM Step 5: Install frontend dependencies
REM ---------------------------------------------------------------
echo [5/10] Installing frontend dependencies (npm install)...
if not exist "%FRONTEND_DIR%\package.json" (
    echo [FAILED] frontend\package.json was not found.
    goto :fail
)
pushd "%FRONTEND_DIR%"
call npm install
if errorlevel 1 (
    echo [FAILED] npm install failed.
    popd
    goto :fail
)
popd
echo [OK] Frontend dependencies installed.
echo.

REM ---------------------------------------------------------------
REM Step 6: Build production frontend
REM ---------------------------------------------------------------
echo [6/10] Building production frontend (npm run build)...
pushd "%FRONTEND_DIR%"
call npm run build
if errorlevel 1 (
    echo [FAILED] Frontend build failed.
    popd
    goto :fail
)
popd
echo [OK] Frontend built to frontend\dist.
echo.

REM ---------------------------------------------------------------
REM Step 7: Create required data directories
REM ---------------------------------------------------------------
echo [7/10] Creating data directories...
for %%D in (database projects downloads reports logs cache) do (
    if not exist "%DATA_DIR%\%%D" mkdir "%DATA_DIR%\%%D"
)
echo [OK] Data directories ready under data\.
echo.

REM ---------------------------------------------------------------
REM Step 8: Create .env from example if missing
REM ---------------------------------------------------------------
echo [8/10] Checking .env configuration file...
if not exist "%ROOT_DIR%\.env" (
    if exist "%ROOT_DIR%\.env.example" (
        copy "%ROOT_DIR%\.env.example" "%ROOT_DIR%\.env" >nul
        echo         Created .env from .env.example. Please review and edit it.
    )
) else (
    echo         .env already exists, leaving it untouched.
)
echo [OK] Configuration checked.
echo.

REM ---------------------------------------------------------------
REM Step 9: Initialize the SQLite database
REM ---------------------------------------------------------------
echo [9/10] Initializing the SQLite database...
pushd "%BACKEND_DIR%"
python -c "from app.database.session import init_db; init_db()" 2>nul
if errorlevel 1 (
    echo         Database init module not available yet - skipping.
    echo         It will be created automatically on first backend start.
) else (
    echo         Database initialized successfully.
)
popd
echo [OK] Database step complete.
echo.

REM ---------------------------------------------------------------
REM Step 10: Verify installation
REM ---------------------------------------------------------------
echo [10/10] Verifying installation...
set "VERIFY_OK=1"
if not exist "%VENV_DIR%\Scripts\python.exe" set "VERIFY_OK=0"
if not exist "%FRONTEND_DIR%\dist" set "VERIFY_OK=0"
if "%VERIFY_OK%"=="0" (
    echo [FAILED] Installation could not be fully verified.
    goto :fail
)

echo [OK] Installation verified.
echo.
echo ============================================================
echo  Installation completed successfully!
echo  Run scripts\run_windows.bat to start Academic Paper Finder ^& Downloader.
echo  Created by Hamid Yarali ^(حمید یارعلی^)
echo ============================================================
endlocal
exit /b 0

:fail
echo.
echo ============================================================
echo  Installation FAILED. Please review the messages above.
echo ============================================================
endlocal
exit /b 1
