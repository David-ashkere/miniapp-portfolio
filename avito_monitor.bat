@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" goto failed
".venv\Scripts\python.exe" -X utf8 "avito-and-sales\avito_bot.py" --monitor
if not errorlevel 1 exit /b 0
:failed
echo Check the Avito setup instructions in START_HERE.md.
pause
exit /b 1
