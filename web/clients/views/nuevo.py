# web/clients/views/nuevo.py
from web.clients.views.editar import formulario_cliente


async def render(app_instance):
    await formulario_cliente(app_instance, None)
