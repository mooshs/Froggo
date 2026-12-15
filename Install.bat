@echo off
cd /d "%~dp0"
py -3 -m venv .venv || goto fail
".venv\Scripts\python.exe" -m pip install --upgrade pip || goto fail
".venv\Scripts\python.exe" -m pip install --upgrade -r requirements.txt || goto fail
echo Froggo installed. Run Launch.bat.
pause
exit /b 0
:fail
echo Installation failed. Install a supported 64-bit Python version and retry.
pause
exit /b 1
