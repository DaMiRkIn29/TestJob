@echo off
chcp 65001 >nul
echo ========================================
echo Установка зависимостей AI Song Separator
echo ========================================
echo.

REM Создание виртуального окружения в папке проекта
if not exist "venv" (
    echo Создание виртуального окружения...
    python -m venv venv
    if errorlevel 1 (
        echo Ошибка: Не удалось создать виртуальное окружение
        echo Убедитесь, что Python установлен и добавлен в PATH
        pause
        exit /b 1
    )
)

REM Активация виртуального окружения
echo Активация виртуального окружения...
call venv\Scripts\activate.bat

REM Обновление pip
echo Обновление pip...
python -m pip install --upgrade pip setuptools wheel

REM Установка зависимостей
echo.
echo Установка зависимостей (это может занять несколько минут)...
echo.
pip install -r requirements.txt

if errorlevel 1 (
    echo.
    echo Ошибка при установке зависимостей
    pause
    exit /b 1
)

echo.
echo ========================================
echo Установка завершена успешно!
echo ========================================
echo.
echo Для запуска программы используйте:
echo   - GUI версия: python gui_separator.py
echo   - CLI версия: python audio_separator.py input_file.mp3
echo.
pause
