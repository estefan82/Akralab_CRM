# web/clients/views/editar.py
from __future__ import annotations

from typing import Optional

from nicegui import app, ui

from web.zcommon import api
from web.zcommon.comun import (
    col_fecha, construir_form, faltan_obligatorios, leer_form, ok, sin_seleccion, slot_boton, tabla, tarjeta,
    titulo_vista,
)

CAMPOS_CLIENTE = [
    ("no_cliente", "Nº Cliente (vacío = automático)", "int"),
    ("nombre", "Nombre / Razón social *", "text"),
    ("contacto", "Persona de contacto", "text"),
    ("telefono", "Teléfono", "text"),
    ("email", "Email", "text"),
    ("fecha_alta", "Fecha alta", "date"),
    ("enable", "Cliente activo", "switch"),
    ("observaciones", "Observaciones", "textarea"),
]
OBLIGATORIOS = {"nombre": "Nombre"}

CAMPOS_DIRECCION = [
    ("nombre", "Nombre / Centro", "text"),
    ("direccion", "Dirección *", "text"),
    ("telefono", "Teléfono", "text"),
    ("email", "Email", "text"),
]
OBLIGATORIOS_DIR = {"direccion": "Dirección"}

COLS_INCIDENCIAS = [
    {"name": "no_ot", "label": "OT", "field": "no_ot", "sortable": True, "align": "left"},
    col_fecha("fecha_inicio", "Inicio"),
    {"name": "equipo", "label": "Equipo", "field": "equipo", "align": "left"},
    {"name": "no_serie", "label": "Nº serie", "field": "no_serie", "align": "left"},
    {"name": "estado_nombre", "label": "Estado", "field": "estado_nombre", "sortable": True, "align": "left"},
    {"name": "abrir", "label": "Abrir", "field": "abrir", "align": "center"},
]


def _texto_direccion(d: dict) -> str:
    partes = [d.get("nombre"), d.get("direccion"), d.get("telefono"), d.get("email")]
    return " · ".join(p for p in partes if p)


async def formulario_cliente(app_instance, cliente_id: Optional[int]) -> None:
    """Alta (cliente_id=None) o edición de un cliente con sus direcciones alternativas."""
    cliente: dict = {}
    if cliente_id:
        cliente = await api.try_get(f"/clientes/{cliente_id}")
        if not cliente:
            sin_seleccion(app_instance, "No se pudo cargar el cliente.")
            return
        titulo_vista(f"Cliente {cliente['no_cliente']} · {cliente['nombre']}", f"ID interno #{cliente['id']}")
    else:
        titulo_vista("Alta de Cliente", "Datos generales y direcciones alternativas.")

    direcciones_nuevas: list[dict] = []   # solo en alta

    with tarjeta().classes("q-gutter-y-lg"):
        ui.label("1. Datos generales").classes("text-subtitle1 text-weight-bold text-primary")
        inputs = construir_form(CAMPOS_CLIENTE, cliente)

        ui.separator()
        ui.label("2. Direcciones alternativas").classes("text-subtitle1 text-weight-bold text-primary")
        lista_dirs = ui.column().classes("w-full q-gutter-y-sm")

        async def pintar_direcciones() -> None:
            lista_dirs.clear()
            if cliente_id:
                dirs = await api.try_get(f"/clientes/{cliente_id}/direcciones", default=[])
            else:
                dirs = direcciones_nuevas
            with lista_dirs:
                if not dirs:
                    ui.label("Sin direcciones alternativas.").classes("t-faint text-italic")
                for i, d in enumerate(dirs):
                    with ui.row().classes("w-full items-center justify-between t-row q-pa-sm rounded-borders"):
                        ui.label(_texto_direccion(d)).classes("t-text")
                        with ui.row().classes("q-gutter-xs"):
                            if cliente_id:
                                ui.button(icon="edit", on_click=lambda d=d: abrir_dialogo(d)) \
                                    .props('flat dense color=primary aria-label="Editar dirección"')
                            ui.button(icon="delete", on_click=lambda d=d, i=i: borrar_direccion(d, i)) \
                                .props('flat dense color=red aria-label="Borrar dirección"')

        async def borrar_direccion(d: dict, idx: int) -> None:
            if cliente_id:
                if await api.try_request("DELETE", f"/clientes/direcciones/{d['id']}") is None:
                    return
                ok("Dirección eliminada")
            else:
                direcciones_nuevas.pop(idx)
            await pintar_direcciones()

        with ui.dialog() as dialogo, ui.card().classes("t-panel q-pa-lg").style("min-width: min(700px, 95vw)"):
            titulo_dlg = ui.label("").classes("text-h6")
            cont_form = ui.column().classes("w-full")
            ctx: dict = {}

            async def guardar_direccion() -> None:
                datos = leer_form(ctx["inputs"])
                if faltan_obligatorios(datos, OBLIGATORIOS_DIR):
                    return
                if not cliente_id:
                    direcciones_nuevas.append(datos)
                elif ctx.get("id"):
                    if await api.try_request("PUT", f"/clientes/direcciones/{ctx['id']}", json=datos) is None:
                        return
                elif await api.try_request("POST", f"/clientes/{cliente_id}/direcciones", json=datos) is None:
                    return
                dialogo.close()
                ok("Dirección guardada")
                await pintar_direcciones()

            with ui.row().classes("w-full justify-end q-gutter-sm q-mt-md"):
                ui.button("Cancelar", on_click=dialogo.close).props("flat")
                ui.button("Guardar", icon="save", on_click=guardar_direccion).props("unelevated color=primary")

        def abrir_dialogo(d: Optional[dict] = None) -> None:
            ctx.clear()
            ctx["id"] = d.get("id") if d else None
            titulo_dlg.text = "Editar dirección" if d else "Nueva dirección"
            cont_form.clear()
            with cont_form:
                ctx["inputs"] = construir_form(CAMPOS_DIRECCION, d or {}, columnas=2)
            dialogo.open()

        ui.button("Añadir dirección", icon="add_location", on_click=lambda: abrir_dialogo()) \
            .props("outline color=primary size=sm")
        await pintar_direcciones()

        async def guardar_cliente() -> None:
            datos = leer_form(inputs)
            if faltan_obligatorios(datos, OBLIGATORIOS):
                return
            for clave in ("no_cliente", "fecha_alta"):   # NOT NULL en BD: vacío = no tocar / automático
                if datos.get(clave) is None:
                    datos.pop(clave, None)
            if cliente_id:
                res = await api.try_request("PUT", f"/clientes/{cliente_id}", json=datos)
            else:
                datos["direcciones"] = direcciones_nuevas
                res = await api.try_request("POST", "/clientes", json=datos)
            if res:
                ok(f"Cliente {res['no_cliente']} guardado")
                app_instance.change_view("buscar")

        with ui.row().classes("w-full justify-end q-mt-lg q-gutter-x-md"):
            ui.button("Volver", icon="arrow_back", on_click=lambda: app_instance.change_view("buscar")) \
                .props("flat")
            ui.button("Guardar cliente", icon="save", on_click=guardar_cliente).props("unelevated color=primary")

    # ---------- Incidencias del cliente (solo en edición) ----------
    if cliente_id:
        incidencias = await api.try_get("/incidencias", default=[], id_cliente=cliente_id)
        with tarjeta().classes("q-mt-md"):
            with ui.row().classes("w-full items-center justify-between"):
                ui.label(f"3. Incidencias ({len(incidencias)})").classes("text-subtitle1 text-weight-bold text-primary")
                ui.button("Nueva incidencia", icon="add", on_click=lambda: _ir_a_incidencia(None, cliente_id)) \
                    .props("unelevated color=secondary size=sm")
            filas = [{**i, "equipo": " ".join(p for p in (i.get("tipo_equipo_nombre"), i.get("marca_nombre"),
                                                          i.get("modelo")) if p)} for i in incidencias]
            t = tabla(COLS_INCIDENCIAS, filas, paginacion=10)
            slot_boton(t, "abrir", "abrir", icono="open_in_new", tooltip="Abrir incidencia")
            t.on("abrir", lambda e: _ir_a_incidencia(e.args["id"], cliente_id))


def _ir_a_incidencia(id_incidencia: Optional[int], id_cliente: int) -> None:
    """Pasa la selección a la página de incidencias a través de la sesión del navegador."""
    app.storage.user["abrir_incidencia"] = {"id": id_incidencia, "id_cliente": id_cliente}
    ui.navigate.to("/incidencias")


async def render(app_instance):
    cliente_id = app_instance.state.get("selected_client_id")
    if not cliente_id:
        titulo_vista("Edición de Cliente")
        sin_seleccion(app_instance, "No hay ningún cliente seleccionado.")
        return
    await formulario_cliente(app_instance, cliente_id)
