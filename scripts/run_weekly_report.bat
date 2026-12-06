@echo off
setlocal

cd /d "%~dp0.."

if not exist "logs" mkdir "logs"

echo ===== %date% %time% Starting HabitIQ weekly report ===== >> logs\weekly_report_output.txt

".venv\Scripts\python.exe" -m src.weekly_report --schema habitiq >> logs\weekly_report_output.txt 2>&1
set RESULT=%ERRORLEVEL%

echo ===== %date% %time% Finished with exit code %RESULT% ===== >> logs\weekly_report_output.txt

exit /b %RESULT%
