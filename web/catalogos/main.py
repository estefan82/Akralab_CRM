# web/catalogos/main.py
# Mantenimiento de catálogos (antes tablas Listado_* de Access) y técnicos. Solo admin.
from __future__ import annotations

from functools import partial

from nicegui import ui

from web.zcommon import api
from web.zcommon.comun import INPUT_PROPS, aviso, ok, slot_boton, tabla, tarjeta, titulo_vista
from web.zcommon.layout import Seccion, pagina_protegida

CATALOGOS = {
    "estados-incidencia": "Estados de incidencia",
    "tipos-incidencia": "Tipos de incidencia",
    "talleres": "Talleres",
    "tipos-equipo": "Tipos de equipo",
    "marcas": "Marcas",
    "estados-equipo": "Estados de equipo",
}

_SLOT_ESTADO = """
    <q-td :props="props">
        <q-badge :color="props.row.enable ? 'green' : 'red'">{{ props.row.enable ? 'Activo' : 'Desactivado' }}</q-badge>
    </q-td>
"""


async def render_catalogo(tipo: str, app_instance) -> None:
    con_final = tipo == "estados-incidencia"
    titulo_vista(CATALOGOS[tipo], "Desactiva los valores que ya no se usen: los que tienen incidencias no se pueden borrar.")

    cols = [
        {"name": "orden", "label": "Orden", "field": "orden", "sortable": True, "align": "left"},
        {"name": "nombre", "label": "Nombre", "field": "nombre", "sortable": True, "align": "left"},
    ]
    if con_final:
        cols.append({"name": "es_final", "label": "Estado final", "field": "final_txt", "align": "center"})
    cols += [{"name": "enable", "label": "Estado", "field": "enable", "align": "center"},
             {"name": "acciones", "label": "Editar", "field": "acciones", "align": "center"}]

    with tarjeta():
        with ui.row().classes("w-full justify-end q-mb-md"):
            ui.button("Nuevo", icon="add", on_click=lambda: abrir(None)).props("unelevated color=secondary")
        table = tabla(cols, [], paginacion=25)
        table.add_slot("body-cell-enable", _SLOT_ESTADO)
        slot_boton(table, "acciones", "editar")
        table.on("editar", lambda e: abrir(e.args))

    with ui.dialog() as dlg, ui.card().classes("t-panel q-pa-lg").style("min-width: min(420px, 95vw)"):
        titulo = ui.label("").classes("text-h6")
        nombre = ui.input("Nombre *").props(INPUT_PROPS).classes("w-full")
        orden = ui.number("Orden", value=0, precision=0).props(INPUT_PROPS).classes("w-full")
        es_final = ui.switch("Estado final (se muestra en verde en el listado)", value=False)
        es_final.set_visibility(con_final)
        enable = ui.switch("Activo", value=True)
        ctx: dict = {}

        async def guardar() -> None:
            datos = {"nombre": (nombre.value or "").strip(), "orden": int(orden.value or 0), "enable": enable.value}
            if con_final:
                datos["es_final"] = es_final.value
            if not datos["nombre"]:
                aviso("El nombre es obligatorio.")
                return
            if ctx.get("id"):
                res = await api.try_request("PUT", f"/catalogos/{tipo}/{ctx['id']}", json=datos)
            else:
                res = await api.try_request("POST", f"/catalogos/{tipo}", json=datos)
            if res:
                dlg.close()
                ok(f"'{res['nombre']}' guardado")
                await cargar()

        async def borrar() -> None:
            if await api.try_request("DELETE", f"/catalogos/{tipo}/{ctx['id']}") is not None:
                dlg.close()
                ok("Eliminado")
                await cargar()

        with ui.row().classes("w-full justify-between q-mt-md"):
            btn_borrar = ui.button("Borrar", icon="delete", on_click=borrar).props("flat color=red")
            with ui.row().classes("q-gutter-sm"):
                ui.button("Cancelar", on_click=dlg.close).props("flat")
                ui.button("Guardar", icon="save", on_click=guardar).props("unelevated color=primary")

    def abrir(item) -> None:
        ctx["id"] = item["id"] if item else None
        titulo.text = f"Editar '{item['nombre']}'" if item else "Nuevo elemento"
        nombre.value = item["nombre"] if item else ""
        orden.value = item["orden"] if item else (max((r["orden"] for r in table.rows), default=0) + 10)
        es_final.value = bool(item and item.get("es_final"))
        enable.value = item["enable"] if item else True
        btn_borrar.set_visibility(bool(item))
        dlg.open()

    async def cargar() -> None:
        datos = await api.try_get(f"/catalogos/{tipo}", default=[])
        table.rows = [{**d, "final_txt": "Sí" if d.get("es_final") else ""} for d in datos]

    await cargar()


async def render_tecnicos(app_instance) -> None:
    titulo_vista("Técnicos", "Técnicos que firman las órdenes de trabajo.")
    cols = [
        {"name": "nombre", "label": "Nombre", "field": "nombre", "sortable": True, "align": "left"},
        {"name": "nif", "label": "NIF", "field": "nif", "align": "left"},
        {"name": "usuario", "label": "Usuario de la app", "field": "usuario", "align": "left"},
        {"name": "enable", "label": "Estado", "field": "enable", "align": "center"},
        {"name": "acciones", "label": "Editar", "field": "acciones", "align": "center"},
    ]
    usuarios = {u["id"]: u["username"] for u in await api.try_get("/users", default=[])}

    with tarjeta():
        with ui.row().classes("w-full justify-end q-mb-md"):
            ui.button("Nuevo técnico", icon="person_add", on_click=lambda: abrir(None)).props("unelevated color=secondary")
        table = tabla(cols, [], paginacion=25)
        table.add_slot("body-cell-enable", _SLOT_ESTADO)
        slot_boton(table, "acciones", "editar")
        table.on("editar", lambda e: abrir(e.args))

    with ui.dialog() as dlg, ui.card().classes("t-panel q-pa-lg").style("min-width: min(420px, 95vw)"):
        titulo = ui.label("").classes("text-h6")
        nombre = ui.input("Nombre *").props(INPUT_PROPS).classes("w-full")
        nif = ui.input("NIF").props(INPUT_PROPS).classes("w-full")
        usuario = ui.select(usuarios, label="Usuario de la app (opcional)").props(f"{INPUT_PROPS} clearable") \
            .classes("w-full")
        enable = ui.switch("Activo", value=True)
        ctx: dict = {}

        async def guardar() -> None:
            datos = {"nombre": (nombre.value or "").strip(), "nif": (nif.value or "").strip() or None,
                     "id_usuario": usuario.value, "enable": enable.value}
            if not datos["nombre"]:
                aviso("El nombre es obligatorio.")
                return
            if ctx.get("id"):
                res = await api.try_request("PUT", f"/catalogos/tecnicos/{ctx['id']}", json=datos)
            else:
                res = await api.try_request("POST", "/catalogos/tecnicos", json=datos)
            if res:
                dlg.close()
                ok(f"Técnico {res['nombre']} guardado")
                await cargar()

        with ui.row().classes("w-full justify-end q-gutter-sm q-mt-md"):
            ui.button("Cancelar", on_click=dlg.close).props("flat")
            ui.button("Guardar", icon="save", on_click=guardar).props("unelevated color=primary")

    def abrir(t) -> None:
        ctx["id"] = t["id"] if t else None
        titulo.text = f"Editar {t['nombre']}" if t else "Nuevo técnico"
        nombre.value = t["nombre"] if t else ""
        nif.value = (t or {}).get("nif") or ""
        usuario.value = (t or {}).get("id_usuario")
        enable.value = t["enable"] if t else True
        dlg.open()

    async def cargar() -> None:
        datos = await api.try_get("/catalogos/tecnicos", default=[])
        table.rows = [{**d, "usuario": usuarios.get(d.get("id_usuario"), "")} for d in datos]

    await cargar()


@pagina_protegida("/catalogos", roles={"admin"})
def catalogos_page():
    vistas = [(etiqueta, clave, partial(render_catalogo, clave)) for clave, etiqueta in CATALOGOS.items()]
    return Seccion(
        "Catálogos y técnicos",
        [("Técnicos", "tecnicos", render_tecnicos), *vistas],
        vista_inicial="tecnicos",
        ocultas=(),
    )
