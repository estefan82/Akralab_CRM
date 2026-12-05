# web/clients/views/buscar.py
from __future__ import annotations

from web.zcommon.comun import titulo_vista
from web.zcommon.maestros import listado_maestro

ESTADO_OPTIONS = {"activos": "Activos", "todos": "Todos", "desactivados": "Desactivados"}
ESTADO_PARAMS = {"todos": {}, "activos": {"activo": True}, "desactivados": {"activo": False}}

COLUMNAS = [
    {"name": "no_cliente", "label": "Nº Cliente", "field": "no_cliente", "sortable": True, "align": "left"},
    {"name": "nombre", "label": "Nombre", "field": "nombre", "sortable": True, "align": "left"},
    {"name": "contacto", "label": "Contacto", "field": "contacto", "sortable": True, "align": "left"},
    {"name": "telefono", "label": "Teléfono", "field": "telefono", "align": "left"},
    {"name": "email", "label": "Email", "field": "email", "align": "left"},
    {"name": "enable", "label": "Estado", "field": "enable", "sortable": True, "align": "center"},
]


async def render(app_instance):
    titulo_vista("Búsqueda de Clientes", "Busca por nº de cliente, nombre, contacto, teléfono o email.")
    await listado_maestro(
        app_instance,
        endpoint="/clientes",
        columnas=COLUMNAS,
        preparar_fila=lambda c: c,
        nombre_plural="clientes",
        placeholder="Nº cliente, nombre, contacto...",
        state_prefix="client",
        on_editar=lambda row: app_instance.change_view("editar", selected_client_id=row["id"]),
        estado_options=ESTADO_OPTIONS,
        estado_params=ESTADO_PARAMS,
        botones=[("Nuevo cliente", "person_add", lambda: app_instance.change_view("nuevo"))],
    )
