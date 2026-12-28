@echo off
setlocal
cd /d "%~dp0"
set "PY=py -3"
where py >nul 2>&1 || set "PY=python"
%PY% -c "import cryptography" >nul 2>&1
if errorlevel 1 (
    %PY% -m pip install -r requirements.txt
    if errorlevel 1 goto fail
)
set LAB_HIGH_PORTS=1
%PY% web_app.py --demo
if errorlevel 1 goto fail
exit /b 0
:fail
echo Check Python 3.10+ and the error above.
pause
exit /b 1
