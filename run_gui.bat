@echo off
cd /d "%~dp0"

REM Проверка виртуального окружения
if not exist "venv\Scripts\activate.bat" (
    echo Virtual environment not found!
    echo Run install.bat to install dependencies.
    pause
    exit /b 1
)

call venv\Scripts\activate.bat
python gui_separator.py

if errorlevel 1 (
    echo.
    echo Error while running GUI.
    pause
)