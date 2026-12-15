@echo off
cd /d "%~dp0" || exit /b 1
echo Close all Froggo windows first. Roll back to the previous installation?
choice /C YN
if errorlevel 2 exit /b 0
"runtime\python.exe" start_portable.py --rollback
