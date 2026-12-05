# web/zcommon/footer.py
from datetime import datetime

from nicegui import ui

from web.zcommon import api
from web.zcommon.comun import FMT_UI_RELOJ


def create_footer(get_state, set_api_status=None):
    """
    Footer global con reloj y comprobación periódica de la API (/health).

    :param get_state: función que devuelve el diccionario de estado de la página.
    :param set_api_status: función opcional para actualizar el estado de la API.
    """

    @ui.refreshable
    def render_footer_content():
        state = get_state()
        api_status = state.get("api_status", "offline")
        dot_color = "bg-green-5" if api_status == "ok" else "bg-red-5"
        animation = "animate-pulse" if api_status == "ok" else ""

        with ui.row().classes("items-center q-gutter-md"):
            with ui.row().classes("items-center q-gutter-xs"):
                ui.element("div").classes(f"w-3 h-3 rounded-full {dot_color} {animation}")
                ui.label(f"API: {api_status.upper()}").classes("text-weight-bold text-caption")
            ui.separator().props("vertical")
            ui.label(f'Usuario: {state.get("username", "Invitado")}')
            ui.label(f'Rol: {state.get("role", "N/A")}')
            ui.separator().props("vertical")
            ui.label(f'Estado: {state.get("status_message", "")}').classes("text-italic opacity-80")

    with ui.footer().classes(
            "t-chrome q-px-md q-py-sm items-center justify-between border-t"):
        render_footer_content()
        clock_label = ui.label().classes("text-weight-medium")
        ui.timer(1.0, lambda: clock_label.set_text(datetime.now().strftime(FMT_UI_RELOJ)))

    async def check_api_health():
        new_status = "ok" if await api.health() else "offline"
        state = get_state()
        if state.get("api_status") != new_status:
            if set_api_status:
                set_api_status(new_status)
            else:
                state["api_status"] = new_status
                state["status_message"] = "Sistema operativo" if new_status == "ok" else "API no disponible"
            render_footer_content.refresh()  # noqa

    ui.timer(10.0, check_api_health)
    return render_footer_content
