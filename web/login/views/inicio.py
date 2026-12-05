# web/login/views/inicio.py
from __future__ import annotations

import jwt  # PyJWT
from nicegui import app, ui

from web.zcommon import api


async def handle_login(username_input, password_input, parent) -> None:
    """Pide el token a la API, decodifica los claims y los guarda en app.storage.user."""
    user = (username_input.value or "").strip()
    pwd = password_input.value or ""
    if not user or not pwd:
        ui.notify("Completa usuario y contraseña.", type="warning", position="bottom-right")
        return

    try:
        data = await api.login(user, pwd)
    except api.ApiError as e:
        msg = "No hay conexión con la API." if e.status == 0 else e.detail
        ui.notify(f"Error: {msg}", type="negative", position="bottom-right", icon="error")
        parent.state["status_message"] = "Fallo de autenticación"
        parent.refresh_footer_content.refresh()
        return

    token = data.get("access_token")
    try:
        payload = jwt.decode(token, options={"verify_signature": False})
    except jwt.PyJWTError:
        payload = {}

    app.storage.user.update({
        "authenticated": True,
        "access_token": token,
        "username": payload.get("sub", user),
        "role": payload.get("role", "empleado"),
    })
    me = await api.try_get("/users/me", default={})
    app.storage.user["user_id"] = me.get("id")
    ui.notify(f"¡Bienvenido {app.storage.user['username']}!", type="positive", position="bottom-right")
    ui.navigate.to("/incidencias")


def render(parent):
    """Vista de inicio de sesión."""

    async def submit_login():
        await handle_login(username_input, password_input, parent)

    with ui.column().classes("w-full h-full items-center justify-center q-pa-lg"):
        with ui.column().classes(
                "w-full max-w-md items-center text-center q-gutter-y-sm q-pa-xl t-panel rounded-borders shadow-3"):
            ui.icon("lock", size="3rem").classes("text-primary q-mb-sm")
            ui.label("Acceso al CRM Akralab").classes("text-h5 text-weight-bold t-text")
            ui.label("Introduce tus credenciales de acceso").classes("t-muted q-mb-md")

            with ui.column().classes("w-full q-gutter-y-md text-left"):
                username_input = ui.input("Usuario").props("outlined dense autofocus") \
                    .classes("w-full").on("keydown.enter", submit_login)
                password_input = ui.input("Contraseña", password=True, password_toggle_button=True) \
                    .props("outlined dense").classes("w-full").on("keydown.enter", submit_login)

            ui.button("Iniciar Sesión", on_click=submit_login).props("unelevated color=primary") \
                .classes("w-full q-mt-md")
