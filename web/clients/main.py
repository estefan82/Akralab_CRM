# web/clients/main.py
from web.clients.views import buscar, config, editar, nuevo
from web.zcommon.layout import Seccion, pagina_protegida


@pagina_protegida("/clients")
def clients_page():
    return Seccion(
        "Clientes",
        [
            ("Nuevo", "nuevo", nuevo.render),
            ("Buscar", "buscar", buscar.render),
            ("Editar", "editar", editar.render),
            ("Configuración", "config", config.render),
        ],
        state_extra={"client_estado": "activos", "client_search": "", "table_pagination": 15,
                     "selected_client_id": None},
    )
