@echo off
rem Double click this file to find out which part of the tutor is not working
pushd "%~dp0"
set PYTHONUTF8=1
if exist nios_gemini\Scripts\python.exe (
    nios_gemini\Scripts\python.exe check.py
) else (
    echo The tutor is not set up yet. Open start.bat first.
)
pause
