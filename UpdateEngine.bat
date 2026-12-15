@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Run Install.bat first.
 pause
 exit /b 1
)
echo Close Froggo before updating.
pause
".venv\Scripts\python.exe" -m pip install --upgrade -r requirements.txt
pause
