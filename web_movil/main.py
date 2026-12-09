# web_movil/main.py
# Web móvil para que el cliente firme los partes en el móvil del técnico (puerto 8091).
# Proceso NiceGUI independiente de la web de escritorio; habla con la misma API.
import os
import sys
import uuid
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:  # Permite arrancar con "python web_movil/main.py" sin PYTHONPATH
    sys.path.insert(0, str(RAIZ))

# Carga el .env de la raíz antes de importar las páginas (leen os.getenv al importarse)
try:
    from dotenv import load_dotenv

    load_dotenv(RAIZ / ".env", override=False)
except ImportError:
    pass

from nicegui import ui

# Importar las páginas para que registren sus @ui.page
import web_movil.login  # noqa: F401
import web_movil.pendientes  # noqa: F401
import web_movil.incidencia  # noqa: F401
from web.zcommon.tema import instalar_tema
from web_movil.comun import instalar_estilos

instalar_tema()
instalar_estilos()

SESSION_SECRET = os.getenv("STORAGE_SECRET") or str(uuid.uuid4())

def main():
    """Arranca la web móvil (también lo usa el lanzador del .exe)."""
    try:
        ui.run(
            title="Akralab · Firma",
            # 0.0.0.0 para que los móviles de la red local puedan entrar (la API sigue solo en local)
            host=os.getenv("WEB_MOVIL_HOST", "0.0.0.0"),
            port=int(os.getenv("WEB_MOVIL_PORT", "8091")),
            reload=False,
            show=False,
            favicon=RAIZ / "web" / "app01.ico",
            storage_secret=SESSION_SECRET,
            # Cookie propia: si el mismo navegador abre la web de escritorio (8090) no se pisan las sesiones
            session_middleware_kwargs={"session_cookie": "akralab_movil_session"},
            viewport="width=device-width, initial-scale=1, viewport-fit=cover",
            language="es",
        )
    except (KeyboardInterrupt, SystemExit):
        print("Servidor detenido manualmente.")
    except Exception as e:
        print(f"Error crítico al iniciar la web móvil: {e}", file=sys.stderr)


if __name__ in {"__main__", "__mp_main__"}:
    main()
