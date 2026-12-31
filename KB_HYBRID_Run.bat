@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
where py >nul 2>nul
if errorlevel 1 (
  set "PY=python"
) else (
  set "PY=py -3"
)
%PY% kb-rate\hybrid_gui.py
if errorlevel 1 echo Failed. Python 3 with Tkinter and Git are required.
pause
endlocal
