@echo off
rem Double-click to open the Research Brief Generator in your browser.
title Research Brief Generator
cd /d "%~dp0"
set "PYTHON=..\..\venv\Scripts\python.exe"
if not exist "%PYTHON%" set "PYTHON=python"
"%PYTHON%" main.py --web
if errorlevel 1 (
    echo.
    echo It could not start. If the message above mentions a missing module, run: pip install -r requirements.txt
    pause
)
