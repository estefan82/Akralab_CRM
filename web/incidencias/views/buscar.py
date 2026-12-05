# web/incidencias/views/buscar.py
# Listado de incidencias. Filtra en la API; por defecto muestra las pendientes (sin fecha de fin,
# como la consulta "Incidencias Pendientes" de Access).
from __future__ import annotations

from nicegui import ui

from web.zcommon import api
from web.zcommon.catalogos import opciones
from web.zcommon.comun import INPUT_PROPS, col_fecha, fecha_api, input_fecha, slot_boton, tabla, tarjeta, titulo_vista

COLUMNAS = [
    {"name": "no_ot", "label": "OT", "field": "no_ot", "sortable": True, "align": "left"},
    col_fecha("fecha_inicio", "Inicio"),
    {"name": "cliente", "label": "Cliente", "field": "cliente", "sortable": True, "align": "left"},
    {"name": "equipo", "label": "Equipo", "field": "equipo", "sortable": True, "align": "left"},
    {"name": "no_serie", "label": "Nº serie", "field": "no_serie", "align": "left"},
    {"name": "tipo_incidencia_nombre", "label": "Tipo", "field": "tipo_incidencia_nombre", "sortable": True,
     "align": "left"},
    {"name": "taller_nombre", "label": "Taller", "field": "taller_nombre", "sortable": True, "align": "left"},
    {"name": "estado", "label": "Estado", "field": "estado_nombre", "sortable": True, "align": "center"},
    {"name": "acciones", "label": "Abrir", "field": "acciones", "align": "center"},
]


def preparar_fila(i: dict) -> dict:
    equipo = " ".join(p for p in (i.get("tipo_equipo_nombre"), i.get("marca_nombre"), i.get("modelo")) if p)
    return {**i, "cliente": f"{i.get('no_cliente') or ''} · {i.get('cliente_nombre') or ''}", "equipo": equipo}


async def render(app_instance):
    state = app_instance.state
    titulo_vista("Incidencias", "Busca por nº de OT, cliente, modelo o nº de serie.")

    estados = await opciones("estados-incidencia")
    filtro_estado = {"pendientes": "Pendientes", "finalizadas": "Finalizadas", "todas": "Todas",
                     **{f"e{k}": v for k, v in estados.items()}}
    if state.get("inc_estado") not in filtro_estado:
        state["inc_estado"] = "pendientes"

    with tarjeta():
        with ui.row().classes("w-full items-center justify-between q-mb-md gap-4"):
            with ui.row().classes("items-center gap-2 flex-grow"):
                search = ui.input("Buscar...", placeholder="OT, cliente, modelo, nº serie...",
                                  value=state.get("inc_search", "")) \
                    .props(f"{INPUT_PROPS} clearable debounce=400").classes("w-full max-w-sm")
                with search.add_slot("prepend"):
                    ui.icon("search")
                estado = ui.select(filtro_estado, label="Estado", value=state["inc_estado"]) \
                    .props(f"{INPUT_PROPS} options-dense").classes("w-48")
                desde = input_fecha("Desde", state.get("inc_desde"), clearable=True).classes("w-40")
                hasta = input_fecha("Hasta", state.get("inc_hasta"), clearable=True).classes("w-40")

                def borrar_filtros():
                    search.set_value("")
                    desde.set_value("")
                    hasta.set_value("")
                    estado.set_value("pendientes")

                ui.button("Borrar filtros", icon="filter_alt_off", on_click=borrar_filtros).props("flat dense")
            with ui.row().classes("items-center gap-2"):
                contador = ui.label("").classes("t-muted text-subtitle2")
                ui.button("Nueva incidencia", icon="add", on_click=lambda: app_instance.change_view("nuevo")) \
                    .props("unelevated color=secondary")

        table = tabla(COLUMNAS, [], paginacion=state.get("table_pagination", 15))
        table.add_slot("body-cell-estado", """
            <q-td :props="props">
                <q-badge :color="props.row.estado_final ? 'green' : 'orange'">{{ props.row.estado_nombre }}</q-badge>
                <q-badge v-if="props.row.hotline" color="purple" class="q-ml-xs">Hotline</q-badge>
            </q-td>
        """)
        slot_boton(table, "acciones", "abrir", icono="open_in_new", tooltip="Abrir ficha")
        table.on("abrir", lambda e: app_instance.change_view("editar", selected_incidencia_id=e.args["id"]))
        table.on("row-dblclick", lambda e: app_instance.change_view("editar", selected_incidencia_id=e.args[1]["id"]))

    async def cargar() -> None:
        state.update(inc_search=search.value or "", inc_estado=estado.value or "pendientes",
                     inc_desde=desde.value or "", inc_hasta=hasta.value or "")
        params = {"search": state["inc_search"], "desde": fecha_api(desde.value), "hasta": fecha_api(hasta.value)}
        e = state["inc_estado"]
        if e == "pendientes":
            params["pendientes"] = True
        elif e == "finalizadas":
            params["pendientes"] = False
        elif e.startswith("e"):
            params["id_estado"] = int(e[1:])
        datos = await api.try_get("/incidencias", default=[], **params)
        table.rows = [preparar_fila(d) for d in datos]
        contador.text = f"{len(datos)} incidencias"

    for el in (search, estado, desde, hasta):
        el.on_value_change(cargar)
    await cargar()
