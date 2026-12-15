@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Run Install.bat first.
 pause
 exit /b 1
)
echo This creates or updates Froggo shortcuts on your Desktop and Start menu.
choice /C YN /M "Continue"
if errorlevel 2 exit /b 0
".venv\Scripts\python.exe" windows_identity.py
if errorlevel 1 (
 pause
 exit /b 1
)
echo Open Froggo from its new shortcut. Unpin any old Python or Froggo taskbar shortcut first.
pause
