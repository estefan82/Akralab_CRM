# akralab.py
# Lanzador de la demo completa (PyInstaller: pyinstaller --clean akralab.spec)
#   Akralab.exe              -> arranca API + web + web móvil y abre el navegador
#   Akralab.exe --solo api   -> solo la API      (igual con: web | movil)
import os
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

CONGELADO = getattr(sys, "frozen", False)
RAIZ = Path(sys.executable).resolve().parent if CONGELADO else Path(__file__).resolve().parent

# El .env (opcional) va junto al .exe; los procesos hijos heredan las variables
try:
    from dotenv import load_dotenv

    load_dotenv(RAIZ / ".env", override=False)
except ImportError:
    pass


def _ejecutar_api():
    import uvicorn

    from run_api import _preparar_bd_demo

    _preparar_bd_demo()
    from api.api import app

    uvicorn.run(app, host=os.getenv("API_HOST", "127.0.0.1"), port=int(os.getenv("API_PORT", "8089")))


def _ejecutar_web():
    import web.main

    web.main.main()


def _ejecutar_movil():
    import web_movil.main

    web_movil.main.main()


MODOS = {"api": _ejecutar_api, "web": _ejecutar_web, "movil": _ejecutar_movil}


def _esperar(url: str, segundos: int = 60) -> bool:
    """Espera a que un servicio responda (la primera carga de NiceGUI tarda unos segundos)."""
    fin = time.time() + segundos
    while time.time() < fin:
        try:
            urllib.request.urlopen(url, timeout=2)
            return True
        except Exception:
            time.sleep(1)
    return False


def _lanzar_todo():
    base = [sys.executable] if CONGELADO else [sys.executable, str(Path(__file__).resolve())]
    procesos = []
    try:
        procesos.append(subprocess.Popen([*base, "--solo", "api"], cwd=RAIZ))
        api_url = f"http://127.0.0.1:{os.getenv('API_PORT', '8089')}/health"
        if not _esperar(api_url):
            print("La API no ha arrancado; revisa los mensajes anteriores.", file=sys.stderr)
        procesos.append(subprocess.Popen([*base, "--solo", "web"], cwd=RAIZ))
        procesos.append(subprocess.Popen([*base, "--solo", "movil"], cwd=RAIZ))

        web_url = f"http://127.0.0.1:{os.getenv('WEB_PORT', '8090')}"
        if _esperar(web_url):
            webbrowser.open(web_url)
        print("\n" + "=" * 60)
        print(f"  AKRALAB demo   (usuario: admin / contraseña: admin)")
        print(f"  Web         : {web_url}")
        print(f"  Web móvil   : http://<IP de este equipo>:{os.getenv('WEB_MOVIL_PORT', '8091')}")
        print(f"  API (docs)  : http://127.0.0.1:{os.getenv('API_PORT', '8089')}/docs")
        print("  Cierra esta ventana o pulsa Ctrl+C para salir.")
        print("=" * 60 + "\n")
        while all(p.poll() is None for p in procesos):
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for p in procesos:
            if p.poll() is None:
                p.terminate()


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--solo" and sys.argv[2] in MODOS:
        MODOS[sys.argv[2]]()
    else:
        _lanzar_todo()
