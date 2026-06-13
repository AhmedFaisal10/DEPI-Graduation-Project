@echo off
:: ============================================================
:: schedule_windows.bat
:: Windows Task Scheduler setup for the pipeline
:: ============================================================
::
:: HOW TO USE:
:: 1. Right-click this file → "Run as administrator"
:: 2. It will create a scheduled task called "FinancialPipeline"
:: 3. The task runs run_pipeline.py daily at 8:00 AM
::
:: IMPORTANT: Change PYTHON_PATH and PROJECT_PATH below
:: to match your actual installation paths.
:: ============================================================

:: ---- CONFIGURE THESE ----
set PYTHON_PATH=C:\Users\%USERNAME%\AppData\Local\Programs\Python\Python312\python.exe
set PROJECT_PATH=C:\Users\%USERNAME%\financial-market-data-pipeline
set TASK_NAME=FinancialMarketPipeline
set RUN_TIME=08:00

:: ---- CREATE TASK ----
echo Creating Windows Scheduled Task: %TASK_NAME%

schtasks /create ^
  /tn "%TASK_NAME%" ^
  /tr "\"%PYTHON_PATH%\" \"%PROJECT_PATH%\run_pipeline.py\"" ^
  /sc daily ^
  /st %RUN_TIME% ^
  /ru "%USERNAME%" ^
  /rl HIGHEST ^
  /f

if %ERRORLEVEL% EQU 0 (
    echo.
    echo [SUCCESS] Task scheduled successfully!
    echo Task: %TASK_NAME%
    echo Runs: Daily at %RUN_TIME%
    echo Script: %PROJECT_PATH%\run_pipeline.py
) else (
    echo.
    echo [ERROR] Failed to create task. Try running as administrator.
)

echo.
echo To verify: Open Task Scheduler and look for "%TASK_NAME%"
echo To run now: schtasks /run /tn "%TASK_NAME%"
echo To delete:  schtasks /delete /tn "%TASK_NAME%" /f
pause
