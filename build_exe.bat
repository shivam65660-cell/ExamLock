@echo off
setlocal
cd /d "%~dp0"
echo.
echo ============================================
echo       EXAMLOCK LITE - EXE BUILDER
echo ============================================
echo.
where py >nul 2>nul
if errorlevel 1 (
  echo Python 3 was not found. Install Python 3.10+ from python.org.
  pause
  exit /b 1
)
if not exist ".venv-build\Scripts\python.exe" (
  echo [1/4] Creating build environment...
  py -3 -m venv .venv-build
  if errorlevel 1 goto :error
)
call ".venv-build\Scripts\activate.bat"
echo [2/4] Installing application dependencies...
python -m pip install --upgrade pip
if errorlevel 1 goto :error
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto :error
echo [3/4] Building one-file Windows executable...
python -m PyInstaller --noconfirm --clean --onefile --console --name ExamLock --add-data "templates;templates" --add-data "static;static" launcher.py
if errorlevel 1 goto :error
echo.
echo [4/4] Build completed.
echo EXE location: %CD%\dist\ExamLock.exe
echo Database will be stored under %%LOCALAPPDATA%%\ExamLock\
echo.
pause
exit /b 0
:error
echo.
echo Build failed. Read the error shown above.
pause
exit /b 1
