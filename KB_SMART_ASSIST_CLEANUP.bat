@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set "PYTHONUTF8=1"
where py >nul 2>nul
if errorlevel 1 (set "PY=python") else (set "PY=py -3")
%PY% kb-rate\cleanup_legacy.py
if errorlevel 1 echo Cleanup stopped. Check the message above.
pause
