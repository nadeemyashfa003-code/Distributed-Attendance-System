@echo off
cd /d "%~dp0"
set PY=python
where py >nul 2>nul
if %errorlevel%==0 set PY=py
%PY% app.py
echo.
echo If you see an error above, take a screenshot of this window.
pause
