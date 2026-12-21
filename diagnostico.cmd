@echo off
setlocal
cd /d "%~dp0"
call tools\dev_env.cmd || goto :error
".venv\Scripts\python.exe" app.py --verificar-distribucion "%TEMP%\FlaskManager-Diagnostico.json"
set "FM_DIAGNOSTIC_EXIT=%ERRORLEVEL%"
if exist "%TEMP%\FlaskManager-Diagnostico.json" start "" notepad.exe "%TEMP%\FlaskManager-Diagnostico.json"
exit /b %FM_DIAGNOSTIC_EXIT%

:error
echo No se pudo preparar el diagnostico de desarrollo.
pause
exit /b 1
