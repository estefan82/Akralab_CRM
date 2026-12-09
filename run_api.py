# run_api.py
# Lanzador de la API para el .exe de demo (PyInstaller): pyinstaller api.spec
import os
import shutil
import sys
from pathlib import Path


def _preparar_bd_demo() -> None:
    """Si no existe la BD SQLite junto al .exe, copia la que va empaquetada dentro."""
    if not getattr(sys, "frozen", False):
        return
    destino = Path(sys.executable).resolve().parent / os.getenv("DB_SQLITE_PATH", "sqlite/akralab_demo.sqlite")
    origen = Path(sys._MEIPASS) / "sqlite" / "akralab_demo.sqlite"
    if not destino.exists() and origen.exists():
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origen, destino)


if __name__ == "__main__":
    _preparar_bd_demo()

    import uvicorn

    from api.api import app

    host = os.getenv("API_HOST", "127.0.0.1")
    port = int(os.getenv("API_PORT", "8089"))
    print(f"API AKRALAB en http://{host}:{port}/docs  (Ctrl+C para salir)")
    uvicorn.run(app, host=host, port=port)
