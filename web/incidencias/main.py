# web/incidencias/main.py
from nicegui import app

from web.incidencias.views import buscar, editar, nuevo
from web.zcommon.layout import Seccion, pagina_protegida


@pagina_protegida("/incidencias")
def incidencias_page():
    # Selección enviada desde otra página (p.ej. la ficha del cliente)
    abrir = app.storage.user.pop("abrir_incidencia", None) or {}
    vista = "buscar"
    if abrir.get("id"):
        vista = "editar"
    elif abrir.get("id_cliente"):
        vista = "nuevo"
    return Seccion(
        "Incidencias",
        [
            ("Nueva", "nuevo", nuevo.render),
            ("Buscar", "buscar", buscar.render),
            ("Ficha", "editar", editar.render),
        ],
        vista_inicial=vista,
        state_extra={"inc_search": "", "inc_estado": "pendientes", "inc_desde": "", "inc_hasta": "",
                     "table_pagination": 15, "selected_incidencia_id": abrir.get("id"),
                     "nuevo_id_cliente": abrir.get("id_cliente")},
    )
