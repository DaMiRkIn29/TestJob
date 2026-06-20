@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

:MAIN_MENU
cls
echo ========================================
echo   AI Song Separator - Проверка результатов
echo ========================================
echo.
echo Выберите действие:
echo.
echo   1. Найти и открыть папки с результатами
echo   2. Воспроизвести аудио файлы
echo   3. Просмотреть тексты и переводы
echo   4. Открыть папку с последними результатами
echo   5. Удалить старые результаты
echo   6. Выход
echo.
set /p choice="Введите номер (1-6): "

if "%choice%"=="1" goto FIND_RESULTS
if "%choice%"=="2" goto PLAY_AUDIO
if "%choice%"=="3" goto VIEW_TEXTS
if "%choice%"=="4" goto OPEN_LAST
if "%choice%"=="5" goto CLEANUP
if "%choice%"=="6" goto END
goto MAIN_MENU

:FIND_RESULTS
cls
echo ========================================
echo   Поиск папок с результатами
echo ========================================
echo.
set "search_dir=%~dp0"
set "found=0"

echo Поиск папок *_separated в текущей директории...
echo.

for /d %%d in ("%search_dir%*_separated") do (
    set /a found+=1
    echo [!found!] %%d
)

if !found!==0 (
    echo Папки с результатами не найдены.
    echo.
    pause
    goto MAIN_MENU
)

echo.
echo Найдено папок: !found!
echo.
set /p folder_num="Введите номер папки для открытия (или 0 для возврата): "

if "%folder_num%"=="0" goto MAIN_MENU

set "count=0"
for /d %%d in ("%search_dir%*_separated") do (
    set /a count+=1
    if !count!==%folder_num% (
        echo Открытие папки: %%d
        explorer "%%d"
        goto MAIN_MENU
    )
)

echo Неверный номер папки.
pause
goto MAIN_MENU

:PLAY_AUDIO
cls
echo ========================================
echo   Воспроизведение аудио файлов
echo ========================================
echo.
set "search_dir=%~dp0"
set "found=0"

echo Поиск аудио файлов в папках результатов...
echo.

for /d %%d in ("%search_dir%*_separated") do (
    echo.
    echo Папка: %%~nxd
    echo ----------------------------------------
    
    REM Вокал
    if exist "%%d\*_vocals.wav" (
        for %%f in ("%%d\*_vocals.wav") do (
            set /a found+=1
            echo [!found!] Вокал: %%~nxf
            set "audio_!found!=%%f"
        )
    )
    
    REM Минус
    if exist "%%d\*_minus.wav" (
        for %%f in ("%%d\*_minus.wav") do (
            set /a found+=1
            echo [!found!] Минус: %%~nxf
            set "audio_!found!=%%f"
        )
    )
    
    REM Синтезированный вокал
    if exist "%%d\*_synthesized_vocal.wav" (
        for %%f in ("%%d\*_synthesized_vocal.wav") do (
            set /a found+=1
            echo [!found!] Синтезированный вокал: %%~nxf
            set "audio_!found!=%%f"
        )
    )
    
    REM Финальный трек
    if exist "%%d\*_final_*.wav" (
        for %%f in ("%%d\*_final_*.wav") do (
            set /a found+=1
            echo [!found!] Финальный трек: %%~nxf
            set "audio_!found!=%%f"
        )
    )
    
    REM Другие источники
    if exist "%%d\*_drums.wav" (
        for %%f in ("%%d\*_drums.wav") do (
            set /a found+=1
            echo [!found!] Барабаны: %%~nxf
            set "audio_!found!=%%f"
        )
    )
    if exist "%%d\*_bass.wav" (
        for %%f in ("%%d\*_bass.wav") do (
            set /a found+=1
            echo [!found!] Бас: %%~nxf
            set "audio_!found!=%%f"
        )
    )
    if exist "%%d\*_other.wav" (
        for %%f in ("%%d\*_other.wav") do (
            set /a found+=1
            echo [!found!] Другие инструменты: %%~nxf
            set "audio_!found!=%%f"
        )
    )
)

if !found!==0 (
    echo Аудио файлы не найдены.
    echo.
    pause
    goto MAIN_MENU
)

echo.
echo Найдено файлов: !found!
echo.
set /p file_num="Введите номер файла для воспроизведения (или 0 для возврата): "

if "%file_num%"=="0" goto MAIN_MENU

if defined audio_%file_num% (
    call set "audio_file=%%audio_%file_num%%%"
    echo.
    echo Воспроизведение: !audio_file!
    echo.
    REM Используем ffplay из локальной папки, если доступен
    set "FFPLAY_PATH=%~dp0ffmpeg-master-latest-win64-gpl-shared\bin\ffplay.exe"
    if exist "!FFPLAY_PATH!" (
        "!FFPLAY_PATH!" -autoexit -nodisp "!audio_file!"
    ) else (
        REM Используем системный проигрыватель
        start "" "!audio_file!"
    )
    echo.
    echo Воспроизведение завершено.
    pause
) else (
    echo Неверный номер файла.
    pause
)

goto MAIN_MENU

:VIEW_TEXTS
cls
echo ========================================
echo   Просмотр текстов и переводов
echo ========================================
echo.
set "search_dir=%~dp0"
set "found=0"

echo Поиск текстовых файлов...
echo.

for /d %%d in ("%search_dir%*_separated") do (
    echo.
    echo Папка: %%~nxd
    echo ----------------------------------------
    
    REM Транскрипция
    if exist "%%d\*_transcription.txt" (
        for %%f in ("%%d\*_transcription.txt") do (
            set /a found+=1
            echo [!found!] Транскрипция: %%~nxf
            set "text_!found!=%%f"
        )
    )
    
    REM Перевод
    if exist "%%d\*_translation.txt" (
        for %%f in ("%%d\*_translation.txt") do (
            set /a found+=1
            echo [!found!] Перевод: %%~nxf
            set "text_!found!=%%f"
        )
    )
)

if !found!==0 (
    echo Текстовые файлы не найдены.
    echo.
    pause
    goto MAIN_MENU
)

echo.
echo Найдено файлов: !found!
echo.
set /p file_num="Введите номер файла для просмотра (или 0 для возврата): "

if "%file_num%"=="0" goto MAIN_MENU

if defined text_%file_num% (
    call set "text_file=%%text_%file_num%%%"
    echo.
    echo Открытие файла: !text_file!
    echo.
    REM Открываем в блокноте
    notepad "!text_file!"
) else (
    echo Неверный номер файла.
    pause
)

goto MAIN_MENU

:OPEN_LAST
cls
echo ========================================
echo   Открытие последних результатов
echo ========================================
echo.
set "search_dir=%~dp0"
set "latest_dir="
set "latest_time=0"

echo Поиск самой свежей папки с результатами...
echo.

for /d %%d in ("%search_dir%*_separated") do (
    for %%t in ("%%d") do (
        if %%~zt GTR !latest_time! (
            set "latest_time=%%~zt"
            set "latest_dir=%%d"
        )
    )
)

if defined latest_dir (
    echo Найдена папка: %latest_dir%
    echo.
    echo Открытие папки...
    explorer "!latest_dir!"
    echo.
    echo Содержимое папки:
    echo ----------------------------------------
    dir /b "!latest_dir!"
    echo.
) else (
    echo Папки с результатами не найдены.
    echo.
)

pause
goto MAIN_MENU

:CLEANUP
cls
echo ========================================
echo   Удаление старых результатов
echo ========================================
echo.
set "search_dir=%~dp0"
set "count=0"

echo ВНИМАНИЕ: Это действие удалит все папки с результатами!
echo.
set /p confirm="Вы уверены? (yes/no): "

if /i not "%confirm%"=="yes" (
    echo Отменено.
    pause
    goto MAIN_MENU
)

echo.
echo Удаление папок с результатами...
echo.

for /d %%d in ("%search_dir%*_separated") do (
    set /a count+=1
    echo [!count!] Удаление: %%d
    rd /s /q "%%d" 2>nul
    if !errorlevel!==0 (
        echo     ✓ Удалено
    ) else (
        echo     ✗ Ошибка удаления
    )
)

echo.
if !count!==0 (
    echo Папки для удаления не найдены.
) else (
    echo Удалено папок: !count!
)

pause
goto MAIN_MENU

:END
cls
echo.
echo До свидания!
echo.
timeout /t 2 >nul
exit /b 0
