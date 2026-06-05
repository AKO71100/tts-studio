@echo off
chcp 65001 >nul
echo === TTS Studio — сборка в EXE ===
echo.

where python >nul 2>&1
if errorlevel 1 (
    echo [ОШИБКА] Python не найден. Установи Python 3.10+ с python.org
    pause
    exit /b 1
)

echo [1/4] Устанавливаю зависимости...
python -m pip install pyinstaller edge-tts aiohttp aiofiles keyring --quiet

echo [2/4] Получаю путь к edge_tts...
for /f "delims=" %%i in ('python -c "import edge_tts,os;print(os.path.dirname(edge_tts.__file__))"') do set EDGE_PATH=%%i
echo     Путь: %EDGE_PATH%

echo [3/4] Собираю EXE...
python -m PyInstaller ^
    --onefile ^
    --windowed ^
    --name "TTS-Studio" ^
    --add-data "%EDGE_PATH%;edge_tts" ^
    --hidden-import edge_tts ^
    --hidden-import edge_tts.communicate ^
    --hidden-import edge_tts.list_voices ^
    --hidden-import aiohttp ^
    --hidden-import aiohttp.connector ^
    --hidden-import aiohttp.client ^
    --hidden-import aiofiles ^
    --hidden-import keyring ^
    --hidden-import keyring.backends ^
    tts_studio.py

echo.
echo [4/4] Готово!
echo.
echo   Файл: dist\TTS-Studio.exe
echo.
pause