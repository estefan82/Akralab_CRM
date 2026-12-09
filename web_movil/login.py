# web_movil/login.py
# Acceso con usuario y contraseña (mismo /token de la API que la web de escritorio).
from __future__ import annotations

from pathlib import Path

import jwt  # PyJWT
from nicegui import app, ui

from web.zcommon import api
from web_movil.comun import contenedor

LOGO = Path(__file__).resolve().parent.parent / "web" / "assets" / "logo_akralab.png"


@ui.page("/")
async def pagina_login():
    app.storage.user.clear()

    async def entrar() -> None:
        usuario = (inp_user.value or "").strip()
        clave = inp_pwd.value or ""
        if not usuario or not clave:
            error.text = "Escribe usuario y contraseña."
            return
        boton.props("loading")
        try:
            data = await api.login(usuario, clave)
        except api.ApiError as e:
            error.text = "No hay conexión con el servidor." if e.status == 0 else e.detail
            return
        finally:
            boton.props(remove="loading")
        token = data.get("access_token")
        try:
            payload = jwt.decode(token, options={"verify_signature": False})
        except jwt.PyJWTError:
            payload = {}
        app.storage.user.update({
            "authenticated": True,
            "access_token": token,
            "username": payload.get("sub", usuario),
            "role": payload.get("role", "empleado"),
        })
        ui.navigate.to("/pendientes")

    with contenedor().classes("items-stretch justify-center").style("min-height: 100vh; padding-bottom: 16px"):
        if LOGO.exists():
            ui.image(LOGO).props('fit=contain alt="Akralab"').classes("self-center").style("width: 180px; height: 80px")
        ui.label("Firma de partes").classes("text-h5 text-weight-bold text-center") \
            .props('role="heading" aria-level="1"')
        inp_user = ui.input("Usuario").props(
            'outlined autofocus autocomplete=username autocapitalize=off spellcheck=false enterkeyhint=next') \
            .on("keydown.enter", lambda: inp_pwd.run_method("focus"))
        inp_pwd = ui.input("Contraseña", password=True, password_toggle_button=True) \
            .props("outlined autocomplete=current-password enterkeyhint=go").on("keydown.enter", entrar)
        error = ui.label("").classes("text-negative text-weight-medium").props('role="alert" aria-live="assertive"')
        boton = ui.button("Entrar", icon="login", on_click=entrar).props("unelevated color=primary").classes("m-btn")
