@echo off
REM Windows Task Scheduler entry point.
REM Set the action in Task Scheduler to run THIS file (not run_pipeline.py directly),
REM so the working directory and environment variables resolve correctly.

cd /d "%~dp0"
call venv\Scripts\activate.bat
@REM python run_pipeline.py
"C:\Users\rjhajhar\Music\aqi-pipeline\venv\Scripts\python.exe" run_pipeline.py
