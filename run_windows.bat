@echo off
rem TailingsGuard demo - Windows. Double-click, or run from a terminal with options, e.g.
rem   run_windows.bat --opcua-check
rem First run creates a local Python environment (.venv) and installs the packages (needs internet once).
setlocal
cd /d "%~dp0"

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
  where python >nul 2>nul && set "PY=python"
)
if not defined PY goto nopython

if not exist ".venv\Scripts\python.exe" (
  echo Creating a local Python environment in .venv ...
  %PY% -m venv .venv
  if errorlevel 1 goto nopython
)
set "VPY=.venv\Scripts\python.exe"
echo Installing / checking packages ...
"%VPY%" -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 goto pipfail

if "%~1"=="" (
  "%VPY%" run_demo.py --selftest
  "%VPY%" run_demo.py
  "%VPY%" run_demo.py --life
  "%VPY%" run_demo.py --incidents
) else (
  "%VPY%" run_demo.py %*
)
goto end

:nopython
echo.
echo Python 3.9 or newer was not found. Install it from https://www.python.org/downloads/
echo (tick "Add python.exe to PATH" in the installer), then run this file again.
goto end

:pipfail
echo.
echo Package installation failed. Check the internet connection and run this file again.

:end
echo.
if "%~1"=="" pause
endlocal
