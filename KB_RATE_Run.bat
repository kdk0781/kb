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
echo KB SMART RATE 1.1 MULTI SOURCE
echo 1. Check API [no website changes]
echo 2. Update [local only]
echo 3. Repair [local only]
echo 4. Inspect official table
echo 5. Last published status
echo 6. Run tests
echo 7. Update and push to GitHub [requires Git login]
echo 8. Create blank manual CSV
echo 9. Check manually entered CSV
echo 10. Apply manually entered CSV [local only]
echo 11. Inspect local saved HTML
echo 12. Check local HTML folder
echo 13. Apply local HTML folder [local only]
set /p "choice=Select: "
if "%choice%"=="1" %PY% kb-rate\update.py check-api
if "%choice%"=="2" %PY% kb-rate\update.py update
if "%choice%"=="3" %PY% kb-rate\update.py repair
if "%choice%"=="4" goto inspect
if "%choice%"=="5" %PY% kb-rate\update.py status
if "%choice%"=="6" %PY% -m unittest discover -s kb-rate\tests -v
if "%choice%"=="7" goto upload
if "%choice%"=="8" goto template
if "%choice%"=="9" goto checkcsv
if "%choice%"=="10" goto applycsv
if "%choice%"=="11" goto inspectlocal
if "%choice%"=="12" goto checklocal
if "%choice%"=="13" goto applylocal
goto done
:inspect
set /p "product=Source (mort/hf_fixed/hf_variable/hug_fixed/hug_variable/sgi_fixed/sgi_variable/office): "
%PY% kb-rate\update.py inspect --product "%product%"
goto done
:template
if not exist "kb-rate\inputs" mkdir "kb-rate\inputs"
%PY% kb-rate\update.py template --input "kb-rate\inputs\kb-rate-input.csv"
goto done
:checkcsv
%PY% kb-rate\update.py check-csv --input "kb-rate\inputs\kb-rate-input.csv"
goto done
:applycsv
choice /m "Confirm the CSV is transcribed from the exact official products and conditions"
if errorlevel 2 goto done
%PY% kb-rate\update.py apply-csv --input "kb-rate\inputs\kb-rate-input.csv" --confirm-manual
goto done
:inspectlocal
set /p "source=Source ID: "
set /p "html=Saved HTML path: "
%PY% kb-rate\update.py inspect --product "%source%" --html "%html%"
goto done
:checklocal
%PY% kb-rate\update.py check-local --input "kb-rate\inputs"
goto done
:applylocal
choice /m "Confirm saved public HTML and exact official conditions"
if errorlevel 2 goto done
%PY% kb-rate\update.py apply-local --input "kb-rate\inputs" --confirm-manual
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
