@echo off
REM ================================================================
REM  J2534 Proxy Installer for SDD VM
REM  Run this ONCE in the VM - it does the DLL swap + COM setup
REM ================================================================
echo.
echo ============================================
echo  JLR SDD Proxy Installer
echo ============================================
echo.

set "SDD_PATH=C:\Program Files\Drew Technologies, Inc\J2534\MongoosePro JLR"
set "BACKUP=%USERPROFILE%\Desktop\monpj432.original.dll"

REM Backup original DLL if not already done
if not exist "%BACKUP%" (
    echo [1/5] Backing up original DLL...
    copy "%SDD_PATH%\monpj432.dll" "%BACKUP%" >nul 2>&1
    if exist "%BACKUP%" (
        echo        Original saved to Desktop\monpj432.original.dll
    ) else (
        echo        WARNING: Could not backup original - continuing anyway
    )
) else (
    echo [1/5] Original already backed up on Desktop
)

REM Find the proxy DLL (check shared folder and current dir)
echo [2/5] Locating proxy DLL...
set "DLL="
if exist "\\VBOXSVR\share\monpj432_lilygo.dll" (
    set "DLL=\\VBOXSVR\share\monpj432_lilygo.dll"
    echo        Found in shared folder
)
if exist "monpj432_lilygo.dll" (
    set "DLL=monpj432_lilygo.dll"
    echo        Found in current directory
)
if "%DLL%"=="" (
    echo        ERROR: Cannot find monpj432_lilygo.dll!
    echo        Download it from http://10.0.2.2:8000/ first, then re-run.
    pause
    exit /b 1
)

REM Copy proxy DLL
echo [3/5] Installing proxy DLL...
copy /Y "%DLL%" "%SDD_PATH%\monpj432.dll" >nul 2>&1
if errorlevel 1 (
    echo        ERROR: Failed to copy! Run as Administrator.
    pause
    exit /b 1
)
echo        Installed.

REM Set COM port (user may need to change this)
echo [4/5] Setting LilyGO COM port...
echo        Default is COM3. Check Device Manager -^> Ports if needed.
setx LILYGO_COM COM3 >nul 2>&1
echo        Set LILYGO_COM=COM3

echo [5/5] Done!
echo.
echo ============================================
echo  READY. Now launch SDD and run calibration.
echo  Log will be at C:\j2534_lilygo_log.txt
echo ============================================
echo.
pause
