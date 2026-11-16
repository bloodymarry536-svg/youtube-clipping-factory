@echo off
title YouTube Clipping Factory - Local Dashboard
cd /d "%~dp0"

echo.
echo YouTube Clipping Factory - Local Dashboard
echo -------------------------------------------
echo This temporary setup is for Python 3.8, 32-bit, on Windows 7.
echo It runs only on this laptop at 127.0.0.1.
echo.

python -c "import sys,struct; print('Python:',sys.version.split()[0]); print('Architecture:',struct.calcsize('P')*8,'bit'); sys.exit(0 if sys.version_info[:2]==(3,8) and struct.calcsize('P')*8==32 else 1)"
if errorlevel 1 (
  echo.
  echo ERROR: Python 3.8.x 32-bit was not found.
  echo Install Python 3.8.10 32-bit and enable Add Python to PATH.
  echo Then close and reopen this window and run this file again.
  pause
  exit /b 1
)

if not exist ".env" (
  >".env" echo ALLOW_INSECURE_LOCAL=true
  >>".env" echo DATABASE_PATH=data/factory.sqlite3
  >>".env" echo OUTPUT_DIR=output
)

if not exist "data" mkdir data
if not exist "output" mkdir output

echo.
echo Installing the small, pinned dashboard dependencies.
echo This needs an internet connection. No paid service is used.
python -m pip install "pip==24.3.1"
if errorlevel 1 (
  echo.
  echo Could not prepare pip. Check your internet connection and Python installation.
  pause
  exit /b 1
)

python -m pip install -r requirements-windows7.txt
if errorlevel 1 (
  echo.
  echo Dependency installation failed. Do not install random packages or use paid services.
  pause
  exit /b 1
)

echo.
echo Starting your private local dashboard...
echo Keep this black window open while using the dashboard.
echo Open Chrome at: http://127.0.0.1:8000
echo Press Ctrl+C here to stop the dashboard.
echo.
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
