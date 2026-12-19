@echo off
setlocal
cd /d "%~dp0"
powershell.exe -STA -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\MuMuAutoRunner-Settings.ps1" %*
set EXITCODE=%ERRORLEVEL%
if not "%EXITCODE%"=="0" (
  echo.
  echo MuMu Auto Runner settings stopped with error code %EXITCODE%.
  pause
)
endlocal
exit /b %EXITCODE%
