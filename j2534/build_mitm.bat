@echo off
setlocal

where i686-w64-mingw32-gcc >nul 2>nul
if %ERRORLEVEL%==0 (
  i686-w64-mingw32-gcc -shared -O2 -Wall -Wextra -o monpj432_mitm.dll monpj432_mitm.c monpj432.def -Wl,--kill-at,--major-subsystem-version,5,--minor-subsystem-version,1
  exit /b %ERRORLEVEL%
)

where gcc >nul 2>nul
if %ERRORLEVEL%==0 (
  gcc -m32 -shared -O2 -Wall -Wextra -o monpj432_mitm.dll monpj432_mitm.c monpj432.def -Wl,--kill-at,--major-subsystem-version,5,--minor-subsystem-version,1
  exit /b %ERRORLEVEL%
)

where cl >nul 2>nul
if %ERRORLEVEL%==0 (
  cl /LD /W4 /O2 /D_CRT_SECURE_NO_WARNINGS monpj432_mitm.c /link /DEF:monpj432.def /OUT:monpj432_mitm.dll /SUBSYSTEM:WINDOWS,5.01
  exit /b %ERRORLEVEL%
)

echo No supported C compiler found. Install MinGW-w64 i686 or run from a Visual Studio x86 developer prompt.
exit /b 1
