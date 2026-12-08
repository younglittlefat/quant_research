@echo off
setlocal
if /i "%~1"=="build" (
    for %%A in (%*) do if /i "%%~A"=="--help" goto cargo
    for %%A in (%*) do if /i "%%~A"=="-h" goto cargo
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\verify_gate.ps1" -Full
    if errorlevel 1 exit /b 1
)
:cargo
set "pinned=%LOCALAPPDATA%\QuantResearch\Toolchains\rust-1.100.1-msvc"
if exist "%pinned%\toolchain\bin\cargo.exe" (
    set "PATH=%pinned%\toolchain\bin;%PATH%"
    if not defined CARGO_HOME set "CARGO_HOME=%pinned%\cargo-home"
)
if not defined VSCMD_VER (
    set "PATH=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer;%PATH%"
)
if not defined VSCMD_VER for /f "usebackq delims=" %%I in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do call "%%I\VC\Auxiliary\Build\vcvars64.bat" >nul
cargo.exe %*
exit /b %errorlevel%

