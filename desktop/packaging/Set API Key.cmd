@echo off
rem Opens this Windows user's own SkyGlide key file in Notepad. Nothing is sent anywhere.
set "DIR=%APPDATA%\skyglide"
if not exist "%DIR%" mkdir "%DIR%"
if not exist "%DIR%\.env" copy "%~dp0api-key-template.txt" "%DIR%\.env" >nul
start "" notepad.exe "%DIR%\.env"
