@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set "PYTHONUTF8=1"
where py >nul 2>nul
if errorlevel 1 (set "PY=python") else (set "PY=py -3")
%PY% --version || goto failed
if /i "%~1"=="update" goto scheduled
if /i "%~1"=="check" goto scheduled_check
:menu
echo.
echo =========================================================
echo KB SMART RATE v1.3 FULL AUTO
echo =========================================================
echo 1. Install Playwright (Edge / Chrome)
echo 2. Check 8 official pages - no publish
echo 3. Review and approve collection conditions (once)
echo 4. Collect, verify and automatically upload to GitHub
echo 5. Retry pending GitHub push
echo 6. Open last diagnostic JSON
echo 7. Run existing HYBRID manual tool
echo 8. Run unit tests
echo 9. Install optional Chromium browser
echo 0. Exit
choice /c 1234567890 /n /m "Select: "
if errorlevel 10 goto end
if errorlevel 9 goto chromium
if errorlevel 8 goto tests
if errorlevel 7 goto hybrid
if errorlevel 6 goto report
if errorlevel 5 goto retry
if errorlevel 4 goto update
if errorlevel 3 goto approve
if errorlevel 2 goto check
goto install
:install
%PY% -m pip install -r kb-rate\full_auto_requirements.txt
goto result
:chromium
%PY% -m playwright install chromium
goto result
:check
%PY% kb-rate\full_auto.py check
goto result
:approve
%PY% kb-rate\full_auto.py approve
goto result
:update
%PY% kb-rate\full_auto.py update
goto result
:retry
%PY% kb-rate\full_auto.py retry
goto result
:report
if not exist "kb-rate\inputs\full_auto_last_check.json" (
  echo Run check first.
  goto menu
)
notepad "kb-rate\inputs\full_auto_last_check.json"
goto menu
:hybrid
%PY% kb-rate\hybrid_gui.py
goto result
:tests
%PY% -m unittest discover -s kb-rate\tests -v
goto result
:result
if errorlevel 1 echo Stopped. Review output. Do not force push.
pause
goto menu
:scheduled
%PY% kb-rate\full_auto.py update
exit /b %errorlevel%
:scheduled_check
%PY% kb-rate\full_auto.py check
exit /b %errorlevel%
:failed
echo Python 3.10 or newer is required.
pause
exit /b 1
:end
endlocal
