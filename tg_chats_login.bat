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
"%RADAR_PY%" -c "import telethon" >nul 2>nul
if errorlevel 1 (
    "%RADAR_PY%" -m pip install --quiet --disable-pip-version-check -r radar\requirements.txt
    if errorlevel 1 goto failed
)
"%RADAR_PY%" -X utf8 radar\tg_login.py
if errorlevel 1 goto failed
pause
exit /b 0

:failed
echo Telegram setup did not complete.
pause
exit /b 1
