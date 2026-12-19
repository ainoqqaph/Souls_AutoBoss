@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\MuMuAutoRunner.ps1" %*
set EXITCODE=%ERRORLEVEL%
if not "%EXITCODE%"=="0" (
  echo.
  echo MuMu Auto Runner stopped with error code %EXITCODE%.
  pause
)
endlocal
exit /b %EXITCODE%
