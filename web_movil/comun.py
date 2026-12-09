# web_movil/comun.py
# Piezas comunes de la web móvil: estilos táctiles, cabecera, control de sesión y conversiones de fecha.
from __future__ import annotations

from datetime import date
from typing import Optional

from nicegui import app, ui

from api.schemas import parse_flex_date
from web.zcommon.tema import boton_tema

# Estilos pensados para uso con el dedo: textos grandes, objetivos táctiles >= 48 px y foco visible
_CSS = """
<style>
html { font-size: 17px; }
body { -webkit-text-size-adjust: 100%; }
.m-contenedor { width: 100%; max-width: 640px; margin: 0 auto; padding: 12px 16px 120px; gap: 14px; }
.m-btn { min-height: 52px; font-size: 1.05rem; border-radius: 12px; }
.m-tarjeta { border-radius: 14px; padding: 14px 16px; }
.m-ot { font-size: 1.15rem; font-weight: 700; letter-spacing: .02em; }
.m-etq { font-size: .8rem; font-weight: 600; text-transform: uppercase; letter-spacing: .04em; color: var(--t-muted); }
.m-item { min-height: 72px; border-radius: 12px; margin-bottom: 8px; }
.m-pie { position: fixed; left: 0; right: 0; bottom: 0; z-index: 2000; padding: 10px 16px calc(10px + env(safe-area-inset-bottom));
         background: var(--t-chrome); box-shadow: 0 -2px 10px rgba(0,0,0,.25); }
.m-pie > div { max-width: 640px; margin: 0 auto; }
.q-field__native, .q-field__input { font-size: 1.05rem; }
.q-field__label { font-size: 1rem; }
*:focus-visible { outline: 3px solid #f5a623 !important; outline-offset: 2px; }
</style>
"""


def instalar_estilos() -> None:
    ui.add_head_html(_CSS, shared=True)


def requiere_sesion() -> bool:
    """Si no hay sesión, envía al login y devuelve False."""
    if not app.storage.user.get("authenticated"):
        ui.navigate.to("/")
        return False
    return True


def salir() -> None:
    app.storage.user.clear()
    ui.navigate.to("/")


def cabecera(titulo: str, volver: Optional[str] = None) -> None:
    with ui.header().classes("t-chrome items-center q-px-sm q-py-xs no-wrap").props("elevated"):
        if volver:
            ui.button(icon="arrow_back", on_click=lambda: ui.navigate.to(volver)) \
                .props('flat round size=lg aria-label="Volver"')
        ui.label(titulo).classes("text-h6 text-weight-bold ellipsis col").props('role="heading" aria-level="1"')
        boton_tema()
        ui.button(icon="logout", on_click=salir).props('flat round aria-label="Cerrar sesión"')


def contenedor():
    return ui.column().classes("m-contenedor")


def fecha_iso(v) -> str:
    """Fecha de la API (DD/MM/YYYY u otra) -> 'YYYY-MM-DD' para <input type=date>. Vacía -> ''."""
    d = parse_flex_date(v)
    return d.isoformat() if d else ""


def hoy_iso() -> str:
    return date.today().isoformat()
