@echo off
REM Arranca la API (uvicorn) y la UI web en ventanas separadas
cd /d "%~dp0"

REM Activa el entorno virtual si existe
if exist ".venv\Scripts\activate.bat" call ".venv\Scripts\activate.bat"

REM Añade la raíz del proyecto al path para que funcionen los imports "web.*" y "api.*"
set "PYTHONPATH=%~dp0;%PYTHONPATH%"

start "API - uvicorn" cmd /k uvicorn api.api:app --host 127.0.0.1 --port 8089
start "Web - NiceGUI" cmd /k python web/main.py
