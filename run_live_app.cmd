@echo off
setlocal
set "PYTHONIOENCODING=utf-8"
set "APP_PY=%USERPROFILE%\.local\bin\python3.14.exe"
if not exist "%APP_PY%" set "APP_PY=C:\ProgramData\anaconda3\python.exe"
if not exist "%APP_PY%" (
  echo Python was not found. Install Python 3.9 or newer.
  exit /b 1
)
cd /d "%~dp0"
"%APP_PY%" -m track_d.run_live_app
exit /b %errorlevel%
