# web/zcommon/header.py
# Barra superior: botón del menú lateral, ruta (breadcrumb), tema y usuario. La navegación está en el menú lateral.
from __future__ import annotations

from typing import Callable

from nicegui import app, ui

from web.zcommon.tema import boton_tema


def _iniciales(nombre: str) -> str:
    partes = [p for p in nombre.replace(".", " ").replace("_", " ").split() if p]
    return ("".join(p[0] for p in partes[:2]) or "?").upper()


def create_header(seccion) -> Callable[[], None]:
    """Crea la barra superior y devuelve la función para refrescar el breadcrumb al cambiar de vista."""
    autenticado = app.storage.user.get("authenticated", False)

    with ui.header().classes("t-topbar row items-center no-wrap q-px-md q-py-sm gap-2"):
        ui.button(icon="menu", on_click=seccion.toggle_menu) \
            .props('flat round aria-label="Mostrar u ocultar menú"').classes("t-topbar-btn")

        @ui.refreshable
        def breadcrumb() -> None:
            with ui.element("nav").props('aria-label="Ruta"').classes("row items-center no-wrap gap-1 t-crumbs"):
                for i, texto in enumerate(seccion.ruta_migas()):
                    if i:
                        ui.icon("chevron_right", size="18px").classes("t-faint").props('aria-hidden="true"')
                    ultimo = i == len(seccion.ruta_migas()) - 1
                    ui.label(texto).classes("t-crumb-actual" if ultimo else "t-muted gt-xs")

        breadcrumb()
        ui.space()
        boton_tema()

        if autenticado:
            username = app.storage.user.get("username", "---")
            rol = app.storage.user.get("role", "---")
            with ui.row().classes("items-center no-wrap gap-2 q-ml-sm"):
                ui.avatar(_iniciales(username), color="primary", text_color="white", size="36px") \
                    .classes("text-weight-bold")
                with ui.column().classes("gap-0 gt-xs"):
                    ui.label(username).classes("text-weight-medium t-text").style("line-height:1.2")
                    ui.label(rol.capitalize()).classes("text-caption t-muted").style("line-height:1.2")
            with ui.button(icon="logout", on_click=lambda: ui.navigate.to("/")) \
                    .props('flat round aria-label="Cerrar sesión"').classes("t-topbar-btn"):
                ui.tooltip("Cerrar sesión")

    return breadcrumb.refresh
