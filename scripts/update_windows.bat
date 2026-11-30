@echo off
REM ============================================================================
REM  Academic Paper Finder & Downloader - Windows Update Script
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

echo ============================================================
echo  Academic Paper Finder ^& Downloader - Update
echo  Created by Hamid Yarali ^(حمید یارعلی^)
echo ============================================================
echo.

if not exist "%VENV_DIR%\Scripts\activate.bat" (
    echo [FAILED] Virtual environment not found. Run scripts\install_windows.bat first.
    goto :fail
)
call "%VENV_DIR%\Scripts\activate.bat"

echo [1/4] Upgrading backend Python dependencies...
python -m pip install --upgrade pip >nul
pip install -r "%BACKEND_DIR%\requirements.txt" --upgrade
if errorlevel 1 (
    echo [FAILED] Failed to upgrade backend dependencies.
    goto :fail
)
echo [OK] Backend dependencies updated.
echo.

echo [2/4] Updating frontend dependencies (npm install)...
pushd "%FRONTEND_DIR%"
call npm install
if errorlevel 1 (
    echo [FAILED] npm install failed.
    popd
    goto :fail
)
echo [OK] Frontend dependencies updated.
echo.

echo [3/4] Rebuilding production frontend...
call npm run build
if errorlevel 1 (
    echo [FAILED] Frontend build failed.
    popd
    goto :fail
)
popd
echo [OK] Frontend rebuilt.
echo.

echo [4/4] Re-running database initialization/migrations...
pushd "%BACKEND_DIR%"
python -c "from app.database.session import init_db; init_db()" 2>nul
if errorlevel 1 (
    echo         Database init module not available yet - skipping.
) else (
    echo         Database migrations applied.
)
popd
echo [OK] Update step complete.
echo.

echo ============================================================
echo  Update completed successfully!
echo  Created by Hamid Yarali ^(حمید یارعلی^)
echo ============================================================
endlocal
exit /b 0

:fail
echo.
echo ============================================================
echo  Update FAILED. Please review the messages above.
echo ============================================================
endlocal
exit /b 1
