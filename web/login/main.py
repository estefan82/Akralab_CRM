# web/login/main.py
from nicegui import app, ui

from web.login.views import inicio
from web.zcommon.layout import Seccion


@ui.page("/")
async def login_page():
    # Limpia la sesión de este navegador (cada navegador tiene su propio app.storage.user)
    app.storage.user.clear()
    ui.run_javascript("localStorage.clear(); sessionStorage.clear();")

    await Seccion(
        "Login",
        [("Inicio", "inicio", inicio.render)],
        vista_inicial="inicio",
        ocultas=(),
        state_extra={"username": "---", "role": "---"},
        drawer_open=False,
    ).listo
