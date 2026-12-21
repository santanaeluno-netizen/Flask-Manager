@echo off
setlocal
cd /d "%~dp0"
call tools\dev_env.cmd || goto :error
".venv\Scripts\python.exe" tools\release.py %* || goto :error
exit /b 0

:error
echo No se genero un paquete utilizable. Revisa el error anterior.
pause
exit /b 1
