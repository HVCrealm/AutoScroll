@echo off
:: ╔══════════════════════════════════════════════════════════╗
:: ║  AutoScroll — Windows Build Script                       ║
:: ║  Made by Harsh Vardhan Chopra — @HVCREALM               ║
:: ║                                                          ║
:: ║  Output: dist\AutoScroll.exe  (single portable .exe)    ║
:: ║  Run this script once on any Windows machine with Python ║
:: ╚══════════════════════════════════════════════════════════╝

setlocal enabledelayedexpansion
title AutoScroll Builder — @HVCREALM

echo.
echo  ==========================================
echo   AutoScroll Windows Builder — @HVCREALM
echo  ==========================================
echo.

:: ── Check Python ──────────────────────────────────────────
python --version >nul 2>&1
if errorlevel 1 (
    echo  [ERROR] Python not found. Install from https://python.org
    pause
    exit /b 1
)
echo  [OK] Python found
for /f "tokens=*" %%i in ('python --version') do echo       %%i

:: ── Install / upgrade dependencies ───────────────────────
echo.
echo  [1/4] Installing dependencies...
python -m pip install --upgrade pip --quiet
python -m pip install pynput pyinstaller --quiet
if errorlevel 1 (
    echo  [ERROR] pip install failed. Check your internet connection.
    pause
    exit /b 1
)
echo  [OK] pynput + PyInstaller installed

:: ── Clean previous build ──────────────────────────────────
echo.
echo  [2/4] Cleaning previous build...
if exist build   rmdir /s /q build
if exist dist    rmdir /s /q dist
if exist __pycache__ rmdir /s /q __pycache__
if exist AutoScroll.spec del /q AutoScroll.spec
echo  [OK] Clean done

:: ── Build EXE ─────────────────────────────────────────────
echo.
echo  [3/4] Building AutoScroll.exe — this may take 1-2 minutes...
echo.

python -m PyInstaller ^
    --onefile ^
    --windowed ^
    --name "AutoScroll" ^
    --hidden-import pynput ^
    --hidden-import pynput.keyboard ^
    --hidden-import pynput.mouse ^
    --hidden-import pynput._util ^
    --hidden-import pynput._util.win32 ^
    --collect-all pynput ^
    --uac-admin ^
    autoscroll.py

::   --uac-admin  → tells Windows to always prompt UAC on launch
::   --onefile    → single portable .exe, no folder needed
::   --windowed   → no black console window behind the GUI

if errorlevel 1 (
    echo.
    echo  [ERROR] PyInstaller failed. See errors above.
    pause
    exit /b 1
)

:: ── Verify output ─────────────────────────────────────────
echo.
echo  [4/4] Verifying output...
if not exist "dist\AutoScroll.exe" (
    echo  [ERROR] dist\AutoScroll.exe not found — build failed.
    pause
    exit /b 1
)

:: Get file size
for %%A in ("dist\AutoScroll.exe") do set SIZE=%%~zA
set /a SIZE_MB=!SIZE! / 1048576

echo.
echo  ==========================================
echo   BUILD SUCCESSFUL!
echo  ==========================================
echo.
echo   Output :  dist\AutoScroll.exe
echo   Size   :  ~%SIZE_MB% MB
echo.
echo   Features of the .exe:
echo   - Single file, no Python install needed
echo   - Asks for admin (UAC) on every launch
echo   - Works on Windows 10 and Windows 11
echo   - All settings saved to autoscroll_config.json
echo     next to the .exe
echo.
echo   Share dist\AutoScroll.exe with anyone!
echo.

:: ── Optional: open dist folder ────────────────────────────
set /p OPEN="  Open dist folder now? (y/n): "
if /i "%OPEN%"=="y" explorer dist

pause
