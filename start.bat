@echo off
rem Double click this file to start the tutor on Windows. The first time, it also sets everything up
rem To stop the tutor, press Ctrl+C or close this window
cd /d "%~dp0"
title NIOS Voice Tutor
set "PAGE=http://localhost:7860/client/"
set "PY=nios_gemini\Scripts\python.exe"
rem Read and write all files as UTF-8, like on a Mac
set PYTHONUTF8=1

rem If the tutor is already running, only open the page
curl -s -o nul "%PAGE%" && start "" "%PAGE%" && exit /b

rem Step 1: Python and the libraries
if exist nios_gemini\installed.txt goto key
py -3.12 --version >nul 2>&1
if errorlevel 1 goto nopython
echo Installing the libraries. This is only needed once and can take several minutes...
if not exist "%PY%" py -3.12 -m venv nios_gemini
if errorlevel 1 goto failed
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo done> nios_gemini\installed.txt

rem Step 2: The Gemini API key, saved only on this computer
:key
if exist .env goto material
echo.
echo You need your own Gemini API key. Get one at https://aistudio.google.com/apikey
echo You must be 18 or older to use it.
set "KEY="
set /p "KEY=Paste the key here and press Enter: "
if not defined KEY goto key
> .env echo GEMINI_API_KEY=%KEY%
>> .env echo MODEL=gemini-4-live

rem Step 3: Download the NIOS material and prepare the search
:material
if exist data\ready.txt goto run
if not exist data mkdir data
echo.
echo Downloading the NIOS material, about 200 MB. This is only needed once...
"%PY%" rag\ingest.py 216
set "INGEST=%errorlevel%"
rem If only the past papers failed, the textbook can still be used
"%PY%" -c "import sqlite3, sys; sys.exit(sqlite3.connect('data/nios.db').execute('SELECT count(*) FROM chunks').fetchone()[0] == 0)"
if errorlevel 1 goto failed
"%PY%" rag\embed.py
if errorlevel 1 goto failed
if "%INGEST%"=="0" (
    echo done> data\ready.txt
) else (
    echo.
    echo Some material could not be loaded, see the error above. The tutor will start without it and try again next time.
    pause
)

rem Step 4: Start the tutor, and open the page when it is ready
:run
echo.
echo Starting the tutor. The page will open by itself, then press Connect.
start "" /b powershell -NoProfile -Command "for ($i = 0; $i -lt 240; $i++) { try { Invoke-WebRequest -UseBasicParsing '%PAGE%' | Out-Null; Start-Process '%PAGE%'; break } catch { Start-Sleep -Milliseconds 500 } }"
"%PY%" pipecat_bot\bot.py -t webrtc
echo.
echo The tutor has stopped.
pause
exit /b

:nopython
echo.
echo Python 3.12 is not installed. Install it from https://www.python.org/downloads/windows/ and open this file again.
pause
exit /b

:failed
echo.
echo Something went wrong, see the error above. Check your internet connection and open this file again.
pause
exit /b
