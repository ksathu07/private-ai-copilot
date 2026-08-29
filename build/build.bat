@echo off
REM ============================================================================
REM  Private AI Copilot - Build Script
REM
REM  Builds a standalone Windows executable using PyInstaller.
REM
REM  Usage:
REM    build\build.bat              (default: one-folder mode)
REM    build\build.bat --onefile    (single-file mode, slower startup)
REM    build\build.bat --clean      (clean build artifacts first)
REM    build\build.bat --icon       (regenerate the icon first)
REM
REM  Prerequisites:
REM    pip install pyinstaller pywin32
REM
REM  Output:
REM    dist\PrivateAICopilot\PrivateAICopilot.exe
REM ============================================================================

setlocal enabledelayedexpansion

set SCRIPT_DIR=%~dp0
set PROJECT_DIR=%SCRIPT_DIR%..
set SPEC_FILE=%SCRIPT_DIR%PrivateAICopilot.spec
set ICON_DIR=%SCRIPT_DIR%icons
set ICON_FILE=%ICON_DIR%\app_icon.ico

echo.
echo  ============================================
echo   Private AI Copilot - Build
echo  ============================================
echo.

REM ── Parse arguments ──────────────────────────────────────────────────────
set ONEFILE=0
set CLEAN=0
set GEN_ICON=0

:parse_args
if "%~1"=="" goto :done_args
if /i "%~1"=="--onefile" set ONEFILE=1
if /i "%~1"=="--clean" set CLEAN=1
if /i "%~1"=="--icon" set GEN_ICON=1
shift
goto :parse_args
:done_args

REM ── Generate icon if requested ───────────────────────────────────────────
if %GEN_ICON%==1 (
    echo [1/4] Generating icon...
    python "%SCRIPT_DIR%generate_icon.py"
    if errorlevel 1 (
        echo ERROR: Icon generation failed.
        exit /b 1
    )
    echo.
)

REM ── Generate icon if it doesn't exist ────────────────────────────────────
if not exist "%ICON_FILE%" (
    echo [1/4] Icon not found, generating...
    if not exist "%ICON_DIR%" mkdir "%ICON_DIR%"
    python "%SCRIPT_DIR%generate_icon.py"
    if errorlevel 1 (
        echo WARNING: Icon generation failed, building without icon.
    )
    echo.
)

REM ── Clean build artifacts ────────────────────────────────────────────────
if %CLEAN%==1 (
    echo [1/4] Cleaning build artifacts...
    if exist "%PROJECT_DIR%\build" rmdir /s /q "%PROJECT_DIR%\build"
    if exist "%PROJECT_DIR%\dist" rmdir /s /q "%PROJECT_DIR%\dist"
    echo       Cleaned.
    echo.
)

REM ── Check PyInstaller ────────────────────────────────────────────────────
echo [2/4] Checking PyInstaller...
python -c "import PyInstaller; print('  PyInstaller', PyInstaller.__version__)" 2>nul
if errorlevel 1 (
    echo ERROR: PyInstaller not installed.
    echo        Run: pip install pyinstaller
    exit /b 1
)
echo.

REM ── Build ────────────────────────────────────────────────────────────────
echo [3/4] Building executable...

if %ONEFILE%==1 (
    echo       Mode: onefile (single executable)
    pyinstaller "%SPEC_FILE%" --onefile --noconfirm --clean
) else (
    echo       Mode: onedir (folder with DLLs)
    pyinstaller "%SPEC_FILE%" --noconfirm --clean
)

if errorlevel 1 (
    echo.
    echo ERROR: Build failed. Check the output above for details.
    exit /b 1
)

echo.
echo [4/4] Build complete!

REM ── Report output ────────────────────────────────────────────────────────
set EXE_DIR=%PROJECT_DIR%\dist\PrivateAICopilot
set EXE_PATH=%EXE_DIR%\PrivateAICopilot.exe

if exist "%EXE_PATH%" (
    echo.
    echo  ============================================
    echo   SUCCESS!
    echo  ============================================
    echo.
    echo   Executable: %EXE_PATH%

    REM Calculate folder size
    for /f "tokens=3" %%a in ('dir "%EXE_DIR%" /s /-c 2^>nul ^| findstr /c:"File(s)"') do (
        set SIZE=%%a
    )
    if defined SIZE (
        set /a SIZE_MB=!SIZE! / 1048576
        echo   Size:       ~!SIZE_MB! MB
    )

    echo.
    echo   To run:  "%EXE_PATH%"
    echo   To test: "%EXE_PATH%" --test
    echo.
    echo   To create an installer, install Inno Setup and run:
    echo   iscc "%SCRIPT_DIR%installer.iss"
    echo.
) else (
    echo.
    echo ERROR: Executable not found at expected location.
    echo        Check the build output above for errors.
    exit /b 1
)

endlocal
