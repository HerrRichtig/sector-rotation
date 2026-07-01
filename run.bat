@echo off
set PYTHON=C:\Users\User\AppData\Local\Programs\Python\Python313\python.exe
cd /d "%~dp0"

cls
echo === Sector Analysis System ===

echo [1/4] Collecting data...
%PYTHON% src\collector.py
if %errorlevel% neq 0 (
    echo [ERROR] Collector failed!
    pause
    exit /b
)

echo [2/4] Computing indicators...
%PYTHON% src\engine.py
if %errorlevel% neq 0 (
    echo [ERROR] Engine failed!
    pause
    exit /b
)

echo [3/4] Running backtest...
%PYTHON% src\backtest.py
if %errorlevel% neq 0 (
    echo [WARNING] Backtest failed, continuing...
)

echo [4/4] Generating report...
%PYTHON% src\reporter.py
if %errorlevel% neq 0 (
    echo [ERROR] Reporter failed!
    pause
    exit /b
)

echo === Done! Report saved to reports/ ===
pause
