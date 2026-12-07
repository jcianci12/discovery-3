@echo off
setlocal

set TARGET=C:\Program Files\Drew Technologies, Inc\J2534\MongoosePro JLR

if not exist "%TARGET%\monpj432.original.dll" (
  echo Backup not found: "%TARGET%\monpj432.original.dll"
  exit /b 1
)

copy /Y "%TARGET%\monpj432.original.dll" "%TARGET%\monpj432.dll" || exit /b 1
echo Restored original monpj432.dll.
exit /b 0
