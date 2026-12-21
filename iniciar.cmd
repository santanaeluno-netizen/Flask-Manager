@echo off
setlocal
cd /d "%~dp0"
call tools\dev_env.cmd || goto :error
".venv\Scripts\python.exe" app.py %* || goto :error
exit /b 0

:error
echo Flask Manager no pudo iniciar. Revisa el mensaje anterior.
pause
exit /b 1
