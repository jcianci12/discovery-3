@echo off
setlocal

where i686-w64-mingw32-gcc >nul 2>nul
if %ERRORLEVEL%==0 (
  i686-w64-mingw32-gcc -shared -O2 -Wall -Wextra -o monpj432_lilygo.dll monpj432_lilygo.c monpj432.def -Wl,--kill-at
  exit /b %ERRORLEVEL%
)

where gcc >nul 2>nul
if %ERRORLEVEL%==0 (
  gcc -m32 -shared -O2 -Wall -Wextra -o monpj432_lilygo.dll monpj432_lilygo.c monpj432.def -Wl,--kill-at
  exit /b %ERRORLEVEL%
)

where cl >nul 2>nul
if %ERRORLEVEL%==0 (
  cl /LD /W4 /O2 monpj432_lilygo.c /link /DEF:monpj432.def /OUT:monpj432_lilygo.dll
  exit /b %ERRORLEVEL%
)

echo No supported C compiler found. Install MinGW-w64 i686 or run from a Visual Studio x86 developer prompt.
exit /b 1
