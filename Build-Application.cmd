@echo off
setlocal EnableExtensions
set "ROOT=%~dp0"
pushd "%ROOT%"
if not exist "BambuNetworkBridge.exe" call Build-Bridge.cmd
if errorlevel 1 goto :fail
if not exist "telemetry_listener.exe" call Build-Telemetry.cmd
if errorlevel 1 goto :fail
set "PYTHON=python"
if exist ".build-venv\Scripts\python.exe" set "PYTHON=.build-venv\Scripts\python.exe"
%PYTHON% -m PyInstaller --noconfirm --clean --onedir --windowed --name BambuFilamentCompanion --paths vendor --add-data "vendor;vendor" --add-binary "BambuNetworkBridge.exe;." --add-binary "telemetry_listener.exe;." --hidden-import pystray._win32 --hidden-import pystray._util.win32 app.pyw
if errorlevel 1 goto :fail
copy /y "BambuNetworkBridge.exe" "dist\BambuFilamentCompanion\BambuNetworkBridge.exe" >nul
if errorlevel 1 goto :fail
copy /y "telemetry_listener.exe" "dist\BambuFilamentCompanion\telemetry_listener.exe" >nul
if errorlevel 1 goto :fail
echo Build complete: dist\BambuFilamentCompanion
popd
exit /b 0
:fail
echo Build failed. See the first error above.
popd
exit /b 1
