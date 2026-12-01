@echo off
setlocal
cd /d "%~dp0.."

echo ===== %date% %time% starting HabitIQ pipeline >> logs\scheduler_output.txt

".venv\Scripts\python.exe" -m src.main >> logs\scheduler_output.txt 2>&1
set RESULT=%ERRORLEVEL%

".venv\Scripts\python.exe" -m src.alert %RESULT% >> logs\scheduler_output.txt 2>&1

".venv\Scripts\python.exe" -m src.health_check >> logs\scheduler_output.txt 2>&1

echo ===== %date% %time% finished with exit code %RESULT% >> logs\scheduler_output.txt

exit /b %RESULT%
