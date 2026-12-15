@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist "runtime\ready" (
  echo Run Start Froggo.bat first.
  pause
  exit /b 1
)
echo Create or update Froggo shortcuts on your Desktop and Start menu?
choice /C YN
if errorlevel 2 exit /b 0
"runtime\python.exe" windows_identity.py
pause
