@echo off
REM ============================================================
REM  Build the Inventory Manager Windows executable.
REM  Run this ON A WINDOWS MACHINE (double-click, or in a
REM  Command Prompt inside the project folder).
REM  Requires Python 3.10+ installed and on PATH.
REM ============================================================

setlocal
cd /d "%~dp0"

echo.
echo === [1/4] Creating virtual environment (.venv) ===
if not exist ".venv" (
    py -3 -m venv .venv || python -m venv .venv
)

echo.
echo === [2/4] Installing dependencies ===
call ".venv\Scripts\python.exe" -m pip install --upgrade pip
call ".venv\Scripts\python.exe" -m pip install -r requirements.txt
call ".venv\Scripts\python.exe" -m pip install pyinstaller

echo.
echo === [3/4] Building the app with PyInstaller ===
call ".venv\Scripts\python.exe" -m PyInstaller --noconfirm InventoryManager.spec

echo.
echo === [4/4] Done ===
echo.
echo Your app is here:  dist\InventoryManager\InventoryManager.exe
echo Distribute the ENTIRE  dist\InventoryManager  folder (zip it).
echo.
pause
endlocal
