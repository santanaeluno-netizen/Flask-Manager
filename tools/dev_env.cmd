@echo off
setlocal
cd /d "%~dp0.."
if exist ".venv\Scripts\python.exe" goto :validate_venv
where py >nul 2>&1
if errorlevel 1 goto :from_path
py -3.12 -c "import struct,sys; sys.exit(sys.version_info[:2] != (3,12) or struct.calcsize('P') != 8)" >nul 2>&1
if errorlevel 1 goto :from_path
py -3.12 -m venv .venv || exit /b 1
goto :validate_venv

:from_path
python -c "import struct,sys; sys.exit(sys.version_info[:2] != (3,12) or struct.calcsize('P') != 8)" >nul 2>&1
if errorlevel 1 goto :python_error
python -m venv .venv || exit /b 1

:validate_venv
".venv\Scripts\python.exe" -c "import struct,sys; sys.exit(sys.version_info[:2] != (3,12) or struct.calcsize('P') != 8)" || goto :python_error
if not exist ".venv\flaskmanager-runtime.txt" goto :install
fc /b "requirements.txt" ".venv\flaskmanager-runtime.txt" >nul 2>&1
if errorlevel 1 goto :install
if not exist ".venv\flaskmanager-dev.txt" goto :install
fc /b "requirements-dev.txt" ".venv\flaskmanager-dev.txt" >nul 2>&1
if errorlevel 1 goto :install
goto :ocr

:install
".venv\Scripts\python.exe" -m pip install -r requirements-dev.txt || goto :dependencies_error
".venv\Scripts\python.exe" -m pip check || goto :dependencies_error
copy /y requirements.txt ".venv\flaskmanager-runtime.txt" >nul || exit /b 1
copy /y requirements-dev.txt ".venv\flaskmanager-dev.txt" >nul || exit /b 1

:ocr
".venv\Scripts\python.exe" tools\prepare_ocr.py || exit /b 1
exit /b 0

:python_error
echo Se requiere Python 3.12 de 64 bits para desarrollo. Descarga Python desde python.org.
echo Si .venv usa otra version, renombra esa carpeta y vuelve a ejecutar el script.
exit /b 1

:dependencies_error
echo No se pudieron instalar las dependencias de desarrollo. Comprueba la conexion y revisa el error.
exit /b 1
