# web/main.py
import os
import sys
import uuid
from pathlib import Path

# Carga el .env de la raíz antes de importar las páginas (leen os.getenv al importarse).
try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)
except ImportError:
    pass

from nicegui import ui

# Importar las páginas para que registren sus @ui.page
import web.login.main  # noqa: F401
import web.dashboard.main  # noqa: F401
import web.incidencias.main  # noqa: F401
import web.clients.main  # noqa: F401
import web.catalogos.main  # noqa: F401
import web.usuarios.main  # noqa: F401
from web.zcommon.tema import instalar_tema

os.environ.setdefault("APP_NAME", "AKRALAB")
instalar_tema()

# Secreto de sesión: si no se define STORAGE_SECRET, cambia en cada arranque (invalida las sesiones)
SESSION_SECRET = os.getenv("STORAGE_SECRET") or str(uuid.uuid4())

def main():
    """Arranca la web de escritorio (también lo usa el lanzador del .exe)."""
    try:
        ui.run(
            title=os.getenv("APP_NAME", "AKRALAB"),
            host=os.getenv("WEB_HOST", "127.0.0.1"),
            port=int(os.getenv("WEB_PORT", "8090")),
            reload=False,
            show=False,
            favicon=Path(__file__).parent / "app01.ico",
            storage_secret=SESSION_SECRET,
            language="es",
        )
    except (KeyboardInterrupt, SystemExit):
        print("Servidor detenido manualmente.")
    except Exception as e:
        print(f"Error crítico al iniciar el servidor NiceGUI: {e}", file=sys.stderr)


if __name__ in {"__main__", "__mp_main__"}:
    main()
