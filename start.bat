@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "RADAR_PY=.venv\Scripts\python.exe"
if not exist "%RADAR_PY%" (
    where py >nul 2>nul
    if errorlevel 1 (
        python -m venv .venv
    ) else (
        py -3 -m venv .venv
    )
    if errorlevel 1 goto failed
)
"%RADAR_PY%" -c "import flask, bs4" >nul 2>nul
if errorlevel 1 (
    "%RADAR_PY%" -m pip install --quiet --disable-pip-version-check -r radar\requirements.txt
    if errorlevel 1 goto failed
)
if /i "%~1"=="--no-browser" (
    "%RADAR_PY%" radar\app.py
) else (
    "%RADAR_PY%" radar\app.py --open
)
if errorlevel 1 goto failed
exit /b 0

:failed
echo Could not start Freelance OS. Check Python 3, internet access and port 8080.
if /i not "%~1"=="--no-browser" pause
exit /b 1
