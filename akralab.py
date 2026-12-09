# akralab.py
# Lanzador de la demo completa (PyInstaller: pyinstaller --clean akralab.spec)
#   Akralab.exe              -> arranca API + web + web móvil y abre la portada de la demo
#   Akralab.exe --solo api   -> solo la API      (igual con: web | movil)
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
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


# =====================================================================
# PORTADA DE LA DEMO (servidor HTTP mínimo de la librería estándar)
# =====================================================================
API_PORT = os.getenv("API_PORT", "8089")
WEB_PORT = os.getenv("WEB_PORT", "8090")
MOVIL_PORT = os.getenv("WEB_MOVIL_PORT", "8091")
DEMO_PORT = os.getenv("DEMO_PORT", "8088")


def _ip_local() -> str:
    """IP de este equipo en la red local (UDP no envía paquetes; solo elige la interfaz de salida)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def _ruta_logo() -> Path:
    base = Path(getattr(sys, "_MEIPASS", RAIZ))
    return base / "web" / "assets" / "logo_akralab.png"


def _html_portada() -> str:
    ip = _ip_local()
    movil_red = f"http://{ip}:{MOVIL_PORT}"
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AKRALAB · Demo</title>
<link rel="icon" href="/logo.png">
<style>
  :root {{ --azul:#1565c0; --verde:#2e7d32; --texto:#1f2937; --suave:#6b7280; --fondo:#f3f6fa; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif; color:var(--texto);
         background:var(--fondo); min-height:100vh; display:flex; align-items:center; justify-content:center; padding:24px 16px; }}
  main {{ width:100%; max-width:860px; text-align:center; }}
  header img {{ max-height:72px; max-width:260px; }}
  h1 {{ margin:12px 0 4px; font-size:1.7rem; }}
  .sub {{ color:var(--suave); margin:0 0 28px; }}
  .tarjetas {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(260px,1fr)); gap:20px; }}
  .tarjeta {{ background:#fff; border-radius:14px; padding:26px 22px; box-shadow:0 2px 10px rgba(0,0,0,.07);
             display:flex; flex-direction:column; gap:10px; text-align:left; }}
  .tarjeta h2 {{ margin:0; font-size:1.2rem; }}
  .tarjeta p {{ margin:0; color:var(--suave); line-height:1.45; flex:1; }}
  .boton {{ display:block; text-align:center; text-decoration:none; color:#fff; font-weight:600;
           padding:14px; border-radius:10px; margin-top:8px; transition:filter .15s; }}
  .boton:hover {{ filter:brightness(1.1); }}
  .gestion .boton {{ background:var(--azul); }}
  .campo .boton {{ background:var(--verde); }}
  .icono {{ font-size:2rem; }}
  .nota {{ font-size:.85rem; color:var(--suave); }}
  code {{ background:#eef2f7; padding:2px 6px; border-radius:5px; }}
  .info {{ margin-top:26px; background:#fff; border-radius:14px; padding:16px 20px; text-align:left;
          box-shadow:0 2px 10px rgba(0,0,0,.05); font-size:.92rem; line-height:1.7; }}
  .info a {{ color:var(--azul); }}
</style></head>
<body><main>
  <header><img src="/logo.png" alt="AKRALAB" onerror="this.remove()"></header>
  <h1>Demo AKRALAB CRM</h1>
  <p class="sub">Usuario <code>admin</code> · Contraseña <code>admin</code></p>

  <section class="tarjetas">
    <article class="tarjeta gestion">
      <div class="icono">🖥️</div>
      <h2>Gestión (versión completa)</h2>
      <p>Clientes, incidencias, catálogos, usuarios y dashboard. Pensada para oficina y escritorio.</p>
      <a class="boton" href="http://127.0.0.1:{WEB_PORT}" target="_blank" rel="noopener">Abrir gestión</a>
    </article>
    <article class="tarjeta campo">
      <div class="icono">📱</div>
      <h2>Técnico de campo</h2>
      <p>Partes pendientes, completado del parte y firma del cliente en el móvil o la tablet.</p>
      <a class="boton" href="http://127.0.0.1:{MOVIL_PORT}" target="_blank" rel="noopener">Abrir técnico de campo</a>
      <span class="nota">Desde un móvil en la misma red Wi-Fi: <code>{movil_red}</code></span>
    </article>
  </section>

  <section class="info">
    <strong>Direcciones</strong><br>
    Gestión: <a href="http://127.0.0.1:{WEB_PORT}" target="_blank">http://127.0.0.1:{WEB_PORT}</a><br>
    Técnico de campo: <a href="http://127.0.0.1:{MOVIL_PORT}" target="_blank">http://127.0.0.1:{MOVIL_PORT}</a>
    · en red: <code>{movil_red}</code><br>
    API (documentación): <a href="http://127.0.0.1:{API_PORT}/docs" target="_blank">http://127.0.0.1:{API_PORT}/docs</a><br>
    <span class="nota">Para salir, cierra la ventana negra de la consola o pulsa Ctrl+C en ella.</span>
  </section>
</main></body></html>"""


class _Portada(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/logo.png":
            try:
                cuerpo, tipo = _ruta_logo().read_bytes(), "image/png"
            except OSError:
                self.send_error(404)
                return
        else:
            cuerpo, tipo = _html_portada().encode("utf-8"), "text/html; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def log_message(self, *args):
        # Silencia el log de peticiones en la consola
        pass


def _arrancar_portada() -> str | None:
    """Sirve la portada en un hilo; devuelve su URL o None si el puerto está ocupado."""
    try:
        servidor = ThreadingHTTPServer(("127.0.0.1", int(DEMO_PORT)), _Portada)
    except OSError:
        return None
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{DEMO_PORT}"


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

        web_url = f"http://127.0.0.1:{WEB_PORT}"
        portada_url = _arrancar_portada()
        listo = _esperar(web_url) and _esperar(f"http://127.0.0.1:{MOVIL_PORT}")
        if listo:
            webbrowser.open(portada_url or web_url)
        print("\n" + "=" * 60)
        print(f"  AKRALAB demo   (usuario: admin / contraseña: admin)")
        if portada_url:
            print(f"  Portada     : {portada_url}")
        print(f"  Gestión     : {web_url}")
        print(f"  Técnico     : http://{_ip_local()}:{MOVIL_PORT}")
        print(f"  API (docs)  : http://127.0.0.1:{API_PORT}/docs")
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
