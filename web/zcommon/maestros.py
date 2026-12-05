# web/zcommon/maestros.py
# Listado genérico para tablas maestras (clientes, proveedores, artículos).
# Filtra en la API (search + parámetros del estado); la tabla solo pagina lo que recibe.
# Cada vista define sus estados: estado_options (clave -> etiqueta) y
# estado_params (clave -> parámetros extra que se envían a la API).
from __future__ import annotations

from typing import Callable, Optional

from nicegui import ui

from web.zcommon import api
from web.zcommon.comun import INPUT_PROPS, slot_boton, tabla, tarjeta


async def listado_maestro(
        app_instance,
        *,
        endpoint: str,
        columnas: list[dict],
        preparar_fila: Callable[[dict], dict],
        nombre_plural: str,
        placeholder: str,
        state_prefix: str,
        on_editar: Callable[[dict], None],
        estado_options: dict[str, str],
        estado_params: dict[str, dict],
        botones: Optional[list[tuple[str, str, Callable]]] = None,   # (texto, icono, callback)
        params_extra: Optional[dict] = None,
) -> None:
    state = app_instance.state
    k_search, k_estado = f"{state_prefix}_search", f"{state_prefix}_estado"
    estado_defecto = next(iter(estado_options))
    if state.get(k_estado) not in estado_options:
        state[k_estado] = estado_defecto

    with tarjeta():
        with ui.row().classes("w-full items-center justify-between q-mb-md gap-4"):
            with ui.row().classes("items-center gap-2 flex-grow"):
                search_input = ui.input("Buscar...", placeholder=placeholder, value=state.get(k_search, "")) \
                    .props(f"{INPUT_PROPS} clearable debounce=400").classes("w-full max-w-md")
                with search_input.add_slot("prepend"):
                    ui.icon("search")
                estado_select = ui.select(estado_options, label="Estado", value=state[k_estado]) \
                    .props(f"{INPUT_PROPS} options-dense").classes("w-40")
                ui.button("Borrar filtros", icon="filter_alt_off",
                          on_click=lambda: (search_input.set_value(""), estado_select.set_value(estado_defecto))) \
                    .props("flat dense")
            with ui.row().classes("items-center gap-2"):
                contador = ui.label("").classes("t-muted text-subtitle2")
                for texto, icono, cb in botones or []:
                    ui.button(texto, icon=icono, on_click=cb).props("unelevated color=secondary")

        cols = columnas + [{"name": "acciones", "label": "Editar", "field": "acciones", "align": "center"}]
        table = tabla(cols, [], paginacion=state.get("table_pagination", 15))
        table.add_slot("body-cell-enable", """
            <q-td :props="props">
                <q-badge :color="props.row.enable ? 'green' : 'red'">{{ props.row.enable ? 'Activo' : 'Desactivado' }}</q-badge>
            </q-td>
        """)
        slot_boton(table, "acciones", "editar", icono="edit")
        table.on("editar", lambda e: on_editar(e.args))

    async def cargar() -> None:
        state[k_search] = search_input.value or ""
        state[k_estado] = estado_select.value or estado_defecto
        datos = await api.try_get(endpoint, default=[], search=state[k_search],
                                  **estado_params.get(state[k_estado], {}), **(params_extra or {}))
        table.rows = [preparar_fila(d) for d in datos]
        contador.text = f"{len(datos)} {nombre_plural}"

    search_input.on_value_change(cargar)
    estado_select.on_value_change(cargar)
    await cargar()
