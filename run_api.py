# run_api.py
# Punto de entrada del ejecutable (PyInstaller): arranca uvicorn con la app de FastAPI.
# Host y puerto configurables con API_HOST / API_PORT (en el entorno o en el .env).
import os

import uvicorn

from api.api import app

if __name__ == "__main__":
    host = os.getenv("API_HOST", "127.0.0.1")
    port = int(os.getenv("API_PORT", "8089"))
    print(f"CRM Akralab API en http://{host}:{port}/docs  (Ctrl+C para detener)")
    uvicorn.run(app, host=host, port=port)
