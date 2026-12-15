@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist "runtime\pythonw.exe" goto extract
if not exist "froggo.py" goto extract
if exist "runtime\ready" if exist "runtime\packages\PySide6\QtWebEngineCore.pyd" goto launch
"runtime\python.exe" bootstrap.py || goto fail
echo ready >"runtime\ready"
:launch
start "" "runtime\pythonw.exe" "start_portable.py"
exit /b 0
:extract
echo Right-click the Froggo Windows ZIP and choose Extract All first.
goto stop
:fail
echo Check your internet connection and free space, then retry.
echo If this continues, extract a fresh copy into a new writable folder.
:stop
pause
exit /b 1
