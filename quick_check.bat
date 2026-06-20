@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

REM Быстрая проверка последних результатов
set "search_dir=%~dp0"
set "latest_dir="
set "latest_time=0"

echo Поиск последних результатов...
echo.

for /d %%d in ("%search_dir%*_separated") do (
    for %%t in ("%%d") do (
        if %%~zt GTR !latest_time! (
            set "latest_time=%%~zt"
            set "latest_dir=%%d"
        )
    )
)

if not defined latest_dir (
    echo Папки с результатами не найдены.
    echo Запустите обработку трека сначала.
    pause
    exit /b 1
)

echo Найдена папка: %latest_dir%
echo.
echo ========================================
echo   Содержимое папки
echo ========================================
echo.

REM Список файлов
echo АУДИО ФАЙЛЫ:
echo ----------------------------------------
if exist "!latest_dir!\*_vocals.wav" (
    for %%f in ("!latest_dir!\*_vocals.wav") do echo   [V] Вокал: %%~nxf
)
if exist "!latest_dir!\*_minus.wav" (
    for %%f in ("!latest_dir!\*_minus.wav") do echo   [M] Минус: %%~nxf
)
if exist "!latest_dir!\*_synthesized_vocal.wav" (
    for %%f in ("!latest_dir!\*_synthesized_vocal.wav") do echo   [S] Синтезированный вокал: %%~nxf
)
if exist "!latest_dir!\*_final_*.wav" (
    for %%f in ("!latest_dir!\*_final_*.wav") do echo   [F] Финальный трек: %%~nxf
)
echo.

echo ТЕКСТОВЫЕ ФАЙЛЫ:
echo ----------------------------------------
if exist "!latest_dir!\*_transcription.txt" (
    for %%f in ("!latest_dir!\*_transcription.txt") do echo   [T] Транскрипция: %%~nxf
)
if exist "!latest_dir!\*_translation.txt" (
    for %%f in ("!latest_dir!\*_translation.txt") do echo   [T] Перевод: %%~nxf
)
echo.

echo ========================================
echo   Быстрые действия
echo ========================================
echo.
echo   1. Открыть папку
echo   2. Воспроизвести финальный трек
echo   3. Воспроизвести вокал
echo   4. Воспроизвести минус
echo   5. Просмотреть транскрипцию
echo   6. Просмотреть перевод
echo   7. Полное меню проверки
echo   8. Выход
echo.
set /p choice="Выберите действие (1-8): "

if "%choice%"=="1" (
    explorer "!latest_dir!"
    goto END
)

if "%choice%"=="2" (
    for %%f in ("!latest_dir!\*_final_*.wav") do (
        echo Воспроизведение: %%~nxf
        start "" "%%f"
        goto END
    )
    echo Финальный трек не найден.
    pause
    goto END
)

if "%choice%"=="3" (
    for %%f in ("!latest_dir!\*_vocals.wav") do (
        echo Воспроизведение: %%~nxf
        start "" "%%f"
        goto END
    )
    echo Вокал не найден.
    pause
    goto END
)

if "%choice%"=="4" (
    for %%f in ("!latest_dir!\*_minus.wav") do (
        echo Воспроизведение: %%~nxf
        start "" "%%f"
        goto END
    )
    echo Минус не найден.
    pause
    goto END
)

if "%choice%"=="5" (
    for %%f in ("!latest_dir!\*_transcription.txt") do (
        notepad "%%f"
        goto END
    )
    echo Транскрипция не найдена.
    pause
    goto END
)

if "%choice%"=="6" (
    for %%f in ("!latest_dir!\*_translation.txt") do (
        notepad "%%f"
        goto END
    )
    echo Перевод не найден.
    pause
    goto END
)

if "%choice%"=="7" (
    call "%~dp0check_results.bat"
    goto END
)

:END
exit /b 0
