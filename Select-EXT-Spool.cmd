@echo off
chcp 65001 >nul
powershell.exe -NoProfile -File "%~dp0Select-EXT-Spool.ps1"
pause
