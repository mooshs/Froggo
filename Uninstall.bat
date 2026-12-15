@echo off
cd /d "%~dp0"
echo Close Froggo first. This removes its local virtual environment only.
choice /C YN /M "Remove local Python libraries"
if errorlevel 2 exit /b 0
if exist ".venv" rmdir /s /q ".venv"
if exist ".venv" (echo Removal incomplete.) else (echo Local libraries removed.)
echo Source and browser profile are retained.
pause
