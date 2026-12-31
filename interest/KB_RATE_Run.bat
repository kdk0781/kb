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
echo KB SMART RATE 1.0
echo 1. Check API [no website changes]
echo 2. Update [local only]
echo 3. Repair [local only]
echo 4. Inspect official table
echo 5. Last published status
echo 6. Run tests
echo 7. Update and push to GitHub [requires Git login]
set /p "choice=Select: "
if "%choice%"=="1" %PY% kb-rate\update.py check-api
if "%choice%"=="2" %PY% kb-rate\update.py update
if "%choice%"=="3" %PY% kb-rate\update.py repair
if "%choice%"=="4" goto inspect
if "%choice%"=="5" %PY% kb-rate\update.py status
if "%choice%"=="6" %PY% -m unittest discover -s kb-rate\tests -v
if "%choice%"=="7" goto upload
goto done
:inspect
set /p "product=Product (mort/hf/hug/sgi): "
%PY% kb-rate\update.py inspect --product "%product%"
goto done
:upload
git rev-parse --is-inside-work-tree || goto fail
git remote get-url origin | findstr /i /c:"github.com/kdk0781/kb" /c:"github.com:kdk0781/kb" >nul || goto fail
for /f "delims=" %%b in ('git branch --show-current') do if not "%%b"=="main" goto fail
git diff --quiet || goto fail
git diff --cached --quiet || goto fail
git pull --ff-only origin main || goto fail
%PY% kb-rate\update.py update || goto fail
git add -- interest/script.js interest/index.html interest/rate_status.json interest/rate_history.json || goto fail
git diff --cached --quiet && goto done
git diff --cached --stat
choice /m "Commit and push the above files"
if errorlevel 2 goto done
git commit -m "chore: update verified KB rates" || goto fail
git push origin HEAD:main || goto fail
goto done
:fail
echo Failed. No force push performed. Review the error above.
:done
pause
endlocal
