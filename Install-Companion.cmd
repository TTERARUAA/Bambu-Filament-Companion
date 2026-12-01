@echo off
setlocal
powershell.exe -NoProfile -File "%~dp0Install-Companion.ps1"
if errorlevel 1 (
  echo.
  echo Installation failed. Windows PowerShell reported an error; no execution-policy changes were made.
  pause
)
