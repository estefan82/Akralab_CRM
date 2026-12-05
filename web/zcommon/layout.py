# web/zcommon/layout.py
# Estructura común de todas las secciones: menú lateral jerárquico + barra superior + contenido + footer.
from __future__ import annotations

import inspect
import os
from typing import Callable, Iterable, Optional

from nicegui import app, ui

from web.zcommon.config_ui import CFG
from web.zcommon.footer import create_footer
from web.zcommon.header import create_header
from web.zcommon.menu import Grupo, Pagina, grupos_visibles, ubicar

# (etiqueta menú, clave vista, función render(app_instance) sync o async)
MenuConfig = list[tuple[str, str, Callable]]

# Preferencias de la sesión del usuario (se borran al hacer login: vuelven los valores de config.ini)
PREF_MENU_VISIBLE = "pref_menu_visible"
PREF_MENU_COMPACTO = "pref_menu_compacto"


class Seccion:
    """
    Base de cada página. Cada instancia pertenece a UN navegador (NiceGUI crea una por visita),
    así el `state` no se comparte entre usuarios.
    """

    def __init__(self, section_name: str, menu_config: MenuConfig, vista_inicial: str = "buscar",
                 ocultas: Iterable[str] = ("editar",), state_extra: Optional[dict] = None,
                 drawer_open: Optional[bool] = None):
        self.section_name = section_name
        self.menu_config = menu_config
        self.ocultas = set(ocultas)
        self.autenticado = app.storage.user.get("authenticated", False)
        self.state = {
            "active_view": vista_inicial,
            "api_status": "ok",
            "status_message": "Sistema operativo",
            "username": app.storage.user.get("username", "---"),
            "role": app.storage.user.get("role", "---"),
            **(state_extra or {}),
        }
        try:
            self.ruta = ui.context.client.page.path
        except AttributeError:
            self.ruta = ""
        self.grupo, self.pagina = ubicar(self.ruta)

        # drawer_open explícito (p.ej. login) manda; si no, preferencia de la sesión o config.ini
        if drawer_open is None:
            drawer_open = app.storage.user.get(PREF_MENU_VISIBLE, CFG.menu_visible)
        self.drawer_open = drawer_open
        self.compacto = app.storage.user.get(PREF_MENU_COMPACTO, CFG.menu_compacto) if self.autenticado else False

        self.left_drawer = None
        self.refresh_breadcrumb: Callable[[], None] = lambda: None
        self.refresh_footer_content = None
        self.build_ui()

    # ------------------------------------------------------------------
    # Navegación
    # ------------------------------------------------------------------
    def change_view(self, view_name: str, **state) -> None:
        """Cambia de vista; los kwargs se guardan en state (p.ej. selected_id=5)."""
        self.state.update(state)
        self.state["active_view"] = view_name
        self.render_left_menu.refresh()
        self.refresh_breadcrumb()
        self.render_right_content.refresh()

    def etiqueta_vista(self) -> str:
        return next((lbl for lbl, key, _ in self.menu_config if key == self.state["active_view"]), "")

    def ruta_migas(self) -> list[str]:
        migas = []
        if self.grupo and len(self.grupo.paginas) > 1:
            migas.append(self.grupo.etiqueta)
        migas.append(self.pagina.etiqueta if self.pagina else self.section_name)
        vista = self.etiqueta_vista()
        if vista:
            migas.append(vista)
        return migas

    def _vistas_visibles(self) -> list[tuple[str, str]]:
        return [(lbl, key) for lbl, key, _ in self.menu_config if key not in self.ocultas]

    def toggle_menu(self) -> None:
        """Botón ☰: abre/cierra el menú y lo recuerda para las siguientes páginas de la sesión."""
        self.left_drawer.toggle()
        if self.autenticado:
            app.storage.user[PREF_MENU_VISIBLE] = bool(self.left_drawer.value)

    def toggle_compacto(self) -> None:
        self.compacto = not self.compacto
        app.storage.user[PREF_MENU_COMPACTO] = self.compacto
        if self.compacto:
            self.left_drawer.props("mini")
        else:
            self.left_drawer.props(remove="mini")
        self.render_left_menu.refresh()

    # ------------------------------------------------------------------
    # Menú lateral
    # ------------------------------------------------------------------
    def _boton_vista(self, etiqueta: str, clave: str) -> None:
        activo = clave == self.state["active_view"]
        b = ui.button(etiqueta, on_click=lambda c=clave: self.change_view(c), color=None) \
            .props("flat no-caps align=left").classes(f"w-full t-side-sub {'t-side-on' if activo else ''}")
        if activo:
            b.props('aria-current="page"')

    def _boton_pagina(self, pag: Pagina, nivel: int) -> None:
        actual = pag.ruta == self.ruta
        clase = f"w-full t-side-item t-nivel-{nivel} {'t-side-current' if actual else ''}"
        b = ui.button(pag.etiqueta, icon=pag.icono, on_click=lambda r=pag.ruta: ui.navigate.to(r), color=None) \
            .props("flat no-caps align=left").classes(clase)
        if actual:
            b.props('aria-current="page"')
            # Tercer nivel: vistas de la página activa
            with ui.column().classes(f"w-full gap-0 t-side-subs t-nivel-{nivel}"):
                for etiqueta, clave in self._vistas_visibles():
                    self._boton_vista(etiqueta, clave)

    def _grupo_completo(self, g: Grupo) -> None:
        if len(g.paginas) == 1:
            p = g.paginas[0]
            self._boton_pagina(Pagina(g.etiqueta, p.ruta, g.icono), nivel=0)
            return
        abierto = self.grupo is not None and self.grupo.clave == g.clave
        with ui.expansion(g.etiqueta, icon=g.icono, value=abierto) \
                .props("dense header-class=t-side-group expand-icon-class=t-side-muted") \
                .classes("w-full t-side-exp"):
            for p in g.paginas:
                self._boton_pagina(p, nivel=1)

    def _grupo_compacto(self, g: Grupo) -> None:
        activo = self.grupo is not None and self.grupo.clave == g.clave
        clase = f"t-side-mini {'t-side-current' if activo else ''}"
        if len(g.paginas) == 1:
            with ui.button(icon=g.icono, on_click=lambda r=g.paginas[0].ruta: ui.navigate.to(r), color=None) \
                    .props(f'flat round aria-label="{g.etiqueta}"').classes(clase):
                ui.tooltip(g.etiqueta).props('anchor="center right" self="center left"')
            return
        with ui.button(icon=g.icono, color=None).props(f'flat round aria-label="{g.etiqueta}"').classes(clase):
            with ui.menu().props('anchor="top right" self="top left"').classes("t-panel"):
                ui.label(g.etiqueta).classes("text-overline t-muted q-px-md q-pt-sm")
                for p in g.paginas:
                    with ui.menu_item(on_click=lambda r=p.ruta: ui.navigate.to(r)):
                        with ui.row().classes("items-center no-wrap gap-3"):
                            ui.icon(p.icono).classes("t-muted")
                            ui.label(p.etiqueta).classes("text-weight-bold" if p.ruta == self.ruta else "")

    @ui.refreshable
    def render_left_menu(self):
        with ui.column().classes("w-full col no-wrap gap-0 t-side-body"):
            # Marca
            with ui.row().classes("w-full items-center no-wrap gap-3 t-side-brand"):
                with ui.element("div").classes("t-logo"):
                    ui.icon("biotech", size="22px")
                if not self.compacto:
                    with ui.column().classes("gap-0"):
                        ui.label(os.getenv("APP_NAME", "AKRALAB")).classes("t-brand-name")
                        ui.label("Servicio técnico").classes("t-brand-sub")

            # Navegación
            with ui.scroll_area().classes("col w-full t-side-scroll"):
                with ui.element("nav").props('aria-label="Menú principal"').classes("column w-full gap-1 no-wrap"):
                    if not self.autenticado:
                        ui.label(self.section_name).classes("t-side-caption")
                        for etiqueta, clave in self._vistas_visibles():
                            self._boton_vista(etiqueta, clave)
                    elif self.compacto:
                        for g in grupos_visibles(self.state["role"]):
                            self._grupo_compacto(g)
                    else:
                        ui.label("Menú").classes("t-side-caption")
                        for g in grupos_visibles(self.state["role"]):
                            self._grupo_completo(g)

            # Colapsar
            if self.autenticado:
                icono = "keyboard_double_arrow_right" if self.compacto else "keyboard_double_arrow_left"
                texto = "" if self.compacto else "Colapsar menú"
                ui.button(texto, icon=icono, on_click=self.toggle_compacto, color=None) \
                    .props(f'flat no-caps align=left aria-label="{"Expandir menú" if self.compacto else "Colapsar menú"}"') \
                    .classes("w-full t-side-item t-side-foot")

    # ------------------------------------------------------------------
    # Contenido
    # ------------------------------------------------------------------
    @ui.refreshable
    async def render_right_content(self):
        views = {key: func for _, key, func in self.menu_config}
        with ui.column().classes("w-full t-content gap-0"):
            render_func = views.get(self.state["active_view"])
            if render_func is None:
                ui.label("Vista no encontrada").classes("text-negative")
                return
            resultado = render_func(self)
            if inspect.isawaitable(resultado):
                await resultado

    def build_ui(self):
        ui.page_title(f"{self.section_name} · {os.getenv('APP_NAME', 'AKRALAB')}")
        ui.query(".nicegui-content").classes("t-page")

        # Visible = None: Quasar lo abre en escritorio (>=1024px) y lo cierra en móvil, donde taparía el contenido
        with ui.left_drawer(value=None if self.drawer_open else False, top_corner=True, bottom_corner=True) \
                .props(f"width=264 mini-width=72 breakpoint=1023 {'mini' if self.compacto else ''}") \
                .classes("t-side") as drawer:
            self.left_drawer = drawer
            self.render_left_menu()

        self.refresh_breadcrumb = create_header(self)
        # Refreshable asíncrono: la página debe hacer `await seccion.listo`
        self.listo = self.render_right_content()
        self.refresh_footer_content = create_footer(get_state=lambda: self.state)


def sesion_valida(roles: Optional[Iterable[str]] = None) -> bool:
    """Comprueba sesión (y rol) antes de pintar una página protegida."""
    if not app.storage.user.get("authenticated", False):
        ui.notify("Acceso no autorizado. Inicia sesión.", type="warning", position="bottom-right")
        ui.navigate.to("/")
        return False
    if roles and app.storage.user.get("role") not in set(roles):
        ui.notify("No tienes permisos para esta sección.", type="negative", position="bottom-right")
        ui.navigate.to("/incidencias")
        return False
    return True


def pagina_protegida(ruta: str, roles: Optional[Iterable[str]] = None):
    """Decorador: registra la página en `ruta`, exige sesión y espera a que se pinte la Seccion devuelta."""
    def decorador(fn: Callable[[], "Seccion"]):
        @ui.page(ruta)
        async def _pagina():
            if sesion_valida(roles):
                await fn().listo
        return _pagina
    return decorador
