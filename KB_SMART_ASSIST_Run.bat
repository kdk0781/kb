@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set "PYTHONUTF8=1"
where py >nul 2>nul
if errorlevel 1 (set "PY=python") else (set "PY=py -3")
%PY% --version || goto fail
if /i "%~1"=="test" goto test
if /i "%~1"=="setup" goto setup
if /i "%~1"=="vision-setup" goto vision_setup
if /i "%~1"=="vision-check" goto vision_check
%PY% kb-rate\assist_gui.py
if errorlevel 1 goto fail
exit /b 0
:test
%PY% -m unittest discover -s kb-rate\tests -v
exit /b %errorlevel%
:setup
%PY% -m pip install playwright || goto fail
echo Optional browser navigation installed. Opens installed Edge or Chrome.
pause
exit /b 0
:vision_setup
%PY% -m pip install "Pillow>=10.0" || goto fail
:vision_check
%PY% kb-rate\vision.py
if errorlevel 1 goto fail
pause
exit /b 0
:fail
echo SMART VISION failed. Check Python 3.10+ with Tkinter, Git PATH, and error above.
pause
exit /b 1
