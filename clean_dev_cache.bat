@echo off
setlocal

set "SCRIPT=%~dp0clean_dev_cache.ps1"

echo.
echo  ============================================
echo   Development Cache Cleaner
echo  ============================================
echo   Mode 1 : safe  - only pip temp folders
echo   Mode 2 : deep  - also pip cache + conda pkgs
echo.
echo   Running in SAFE mode now.
echo   For deep clean, run:  clean_dev_cache.bat deep
echo.

if /i "%~1"=="deep" (
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT%" -Deep
) else (
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT%"
)

echo.
pause
