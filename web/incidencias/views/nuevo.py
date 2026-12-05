# web/incidencias/views/nuevo.py
from web.incidencias.views.editar import formulario_incidencia


async def render(app_instance):
    id_cliente = app_instance.state.pop("nuevo_id_cliente", None)
    await formulario_incidencia(app_instance, None, id_cliente=id_cliente)
