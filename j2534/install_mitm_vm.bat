@echo off
setlocal

set TARGET=C:\Program Files\Drew Technologies, Inc\J2534\MongoosePro JLR

if not exist "%TARGET%\monpj432.dll" (
  echo Target DLL not found: "%TARGET%\monpj432.dll"
  exit /b 1
)

if not exist "%~dp0monpj432.dll" (
  echo MITM shim not found beside this script: "%~dp0monpj432.dll"
  exit /b 1
)

if not exist "%~dp0monpj432_real.dll" (
  echo Real DLL not found beside this script: "%~dp0monpj432_real.dll"
  exit /b 1
)

if not exist "%TARGET%\monpj432.original.dll" (
  copy "%TARGET%\monpj432.dll" "%TARGET%\monpj432.original.dll" || exit /b 1
)

copy /Y "%~dp0monpj432_real.dll" "%TARGET%\monpj432_real.dll" || exit /b 1
copy /Y "%~dp0monpj432.dll" "%TARGET%\monpj432.dll" || exit /b 1

echo Installed J2534 MITM shim.
echo Log will be written to C:\j2534_mitm_log.txt
exit /b 0
