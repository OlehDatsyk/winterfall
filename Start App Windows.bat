@echo off
rem Winterfall launcher for Windows.
rem Creates a virtual environment on first run, installs the dependencies
rem and starts the simulation. Extra arguments are passed to main.py,
rem e.g.  "Start App Windows.bat" --fullscreen
setlocal
cd /d "%~dp0"
title Winterfall

set "VENV=.venv"
set "VPY=%VENV%\Scripts\python.exe"

if exist "%VPY%" goto install

echo Creating virtual environment in %VENV% ...
set "BASEPY="
where py >nul 2>nul
if not errorlevel 1 (
    py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
    if not errorlevel 1 set "BASEPY=py -3"
)
if not defined BASEPY (
    where python >nul 2>nul
    if not errorlevel 1 (
        python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
        if not errorlevel 1 set "BASEPY=python"
    )
)
if not defined BASEPY (
    echo.
    echo Python 3.11 or newer is required but was not found.
    echo Install it from https://www.python.org/downloads/ ^(tick "Add python.exe to PATH"^)
    echo and run this launcher again.
    pause
    exit /b 1
)
%BASEPY% -m venv "%VENV%"
if errorlevel 1 (
    echo Could not create the virtual environment.
    pause
    exit /b 1
)

:install
echo Checking dependencies ...
"%VPY%" -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 (
    echo.
    echo Installing the dependencies failed. Check your internet connection
    echo and try again, or see README.md ^> Troubleshooting.
    pause
    exit /b 1
)

echo Starting Winterfall ...
"%VPY%" main.py %*
if errorlevel 1 pause
endlocal
