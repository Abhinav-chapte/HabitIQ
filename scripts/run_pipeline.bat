
@echo off
setlocal

cd /d "%~dp0.."

REM Step 1: Run housekeeping before opening scheduler output log
".venv\Scripts\python.exe" -m src.housekeeping > logs\housekeeping_last.txt 2>&1

REM Step 2: Start pipeline
echo ===== %date% %time% starting HabitIQ pipeline >> logs\scheduler_output.txt

".venv\Scripts\python.exe" -m src.main >> logs\scheduler_output.txt 2>&1
set RESULT=%ERRORLEVEL%

REM Step 3: Send pipeline alert
".venv\Scripts\python.exe" -m src.alert %RESULT% >> logs\scheduler_output.txt 2>&1

REM Step 4: Run health check
".venv\Scripts\python.exe" -m src.health_check >> logs\scheduler_output.txt 2>&1

REM Step 5: Finish
echo ===== %date% %time% finished with exit code %RESULT% >> logs\scheduler_output.txt

exit /b %RESULT%
