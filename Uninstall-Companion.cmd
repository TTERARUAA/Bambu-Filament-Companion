@echo off
setlocal
powershell.exe -NoProfile -File "%~dp0Uninstall-Companion.ps1"
if errorlevel 1 (
  echo.
  echo Uninstall did not complete. User data is preserved.
  pause
)
