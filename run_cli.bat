@echo off
chcp 65001 >nul
echo Запуск AI Song Separator (CLI)...
echo.

REM Добавляем локальный ffmpeg (если есть) в PATH
set "FFMPEG_DIR=%~dp0ffmpeg-master-latest-win64-gpl-shared\bin"
if exist "%FFMPEG_DIR%\ffmpeg.exe" (
    set "PATH=%FFMPEG_DIR%;%PATH%"
)

REM Проверка виртуального окружения
if not exist "venv\Scripts\activate.bat" (
    echo Виртуальное окружение не найдено!
    echo Запустите install.bat для установки зависимостей
    pause
    exit /b 1
)

REM Активация виртуального окружения
call venv\Scripts\activate.bat

REM Проверка аргументов
if "%~1"=="" (
    echo Использование: run_cli.bat input_file.mp3 [опции]
    echo.
    echo Примеры:
    echo   run_cli.bat song.mp3
    echo   run_cli.bat song.wav --output ./output
    echo   run_cli.bat song.mp3 --model htdemucs_ft --shifts 4
    echo.
    echo Для полной справки: python audio_separator.py --help
    pause
    exit /b 1
)

REM Запуск CLI
python audio_separator.py %*

if errorlevel 1 (
    echo.
    echo Ошибка при выполнении программы
    pause
)
