# web/dashboard/main.py
# Dashboard de incidencias: KPI, gráficos y configuración persistente por usuario.
from web.dashboard.views import config, panel
from web.zcommon.layout import Seccion, pagina_protegida


@pagina_protegida("/dashboard")
def dashboard_page():
    return Seccion(
        "Dashboard",
        [
            ("Panel", "panel", panel.render),
            ("Configuración", "config", config.render),
        ],
        vista_inicial="panel",
        ocultas=(),
    )
