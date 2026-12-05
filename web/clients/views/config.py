# web/clients/views/config.py
from nicegui import ui

from web.zcommon.comun import INPUT_PROPS, ok, tarjeta, titulo_vista
from web.clients.views.buscar import ESTADO_OPTIONS

DEFAULT_PAGINATION = 15


def render(app_instance):
    state = app_instance.state
    titulo_vista("Configuración de Clientes", "Filtro y paginación por defecto del listado (solo esta sesión).")

    with tarjeta().classes("q-gutter-y-md"):
        estado = ui.select(ESTADO_OPTIONS, label="Filtro por defecto",
                           value=state.get("client_estado", "activos")).props(INPUT_PROPS).classes("w-full")
        pag = ui.number("Filas por página", value=state.get("table_pagination", DEFAULT_PAGINATION),
                        min=5, max=100, step=5, precision=0).props(INPUT_PROPS).classes("w-full")

        def guardar():
            state["client_estado"] = estado.value or "activos"
            state["table_pagination"] = max(5, int(pag.value or DEFAULT_PAGINATION))
            ok("Configuración guardada")

        def borrar():
            estado.value, pag.value = "activos", DEFAULT_PAGINATION
            state.update(client_estado="activos", client_search="", table_pagination=DEFAULT_PAGINATION)
            ok("Filtros restablecidos")

        with ui.row().classes("q-gutter-x-md"):
            ui.button("Guardar", icon="save", on_click=guardar).props("unelevated color=green")
            ui.button("Borrar filtros", icon="filter_alt_off", on_click=borrar).props("outline")
