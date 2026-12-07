# web/zcommon/menu.py
# Estructura jerárquica del menú lateral: grupo -> páginas (-> vistas de la página activa).
from __future__ import annotations

from typing import NamedTuple, Optional


class Pagina(NamedTuple):
    etiqueta: str
    ruta: str
    icono: str


class Grupo(NamedTuple):
    clave: str                      # clave interna (sin tildes)
    etiqueta: str
    icono: str
    paginas: list[Pagina]
    roles: Optional[set[str]] = None


MENU: list[Grupo] = [
    Grupo("dashboard", "Dashboard", "dashboard", [
        Pagina("Dashboard", "/dashboard", "dashboard"),
    ]),
    Grupo("sat", "Servicio técnico", "build", [
        Pagina("Incidencias", "/incidencias", "assignment"),
    ]),
    Grupo("clientes", "Clientes", "groups", [
        Pagina("Clientes", "/clients", "groups"),
    ]),
    Grupo("admin", "Administración", "admin_panel_settings", [
        Pagina("Catálogos y técnicos", "/catalogos", "list_alt"),
        Pagina("Usuarios", "/usuarios", "manage_accounts"),
    ], {"admin"}),
]


def grupos_visibles(rol: Optional[str]) -> list[Grupo]:
    return [g for g in MENU if not g.roles or rol in g.roles]


def ubicar(ruta: str) -> tuple[Optional[Grupo], Optional[Pagina]]:
    """Devuelve (grupo, página) a los que pertenece una ruta."""
    for g in MENU:
        for p in g.paginas:
            if p.ruta == ruta:
                return g, p
    return None, None
