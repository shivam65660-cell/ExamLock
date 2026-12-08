@echo off
setlocal
cd /d "%~dp0"
echo.
echo  ============================================
echo       EXAMLOCK LITE - WINDOWS STARTER
echo  ============================================
echo.
where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher was not found. Install Python 3.10 or newer from python.org.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo [1/3] Creating virtual environment...
  py -3 -m venv .venv
)
call ".venv\Scripts\activate.bat"
echo [2/3] Installing dependencies...
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 (
  echo Dependency installation failed.
  pause
  exit /b 1
)
echo [3/3] Starting ExamLock Lite...
echo Open http://127.0.0.1:5000 in your browser.
python app.py
pause
