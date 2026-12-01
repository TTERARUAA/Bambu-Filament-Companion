@echo off
setlocal EnableExtensions
set "ROOT=%~dp0"
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if not exist "%VSWHERE%" exit /b 1
set "VS_PATH="
for /f "usebackq delims=" %%I in (`"%VSWHERE%" -latest -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VS_PATH=%%I"
if not defined VS_PATH exit /b 1
call "%VS_PATH%\Common7\Tools\VsDevCmd.bat" -arch=x64 -host_arch=x64 >nul
if errorlevel 1 exit /b 1
pushd "%ROOT%"
cl /nologo /std:c++17 /EHsc /O2 /MT /DUNICODE /D_UNICODE "telemetry_listener.cpp" /Fe:"telemetry_listener.exe"
set "RC=%ERRORLEVEL%"
popd
exit /b %RC%
