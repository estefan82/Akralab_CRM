# web/usuarios/main.py
# Gestión de usuarios (solo rol admin).
from __future__ import annotations

from nicegui import app, ui

from web.zcommon import api
from web.zcommon.comun import INPUT_PROPS, aviso, col_fecha, ok, slot_boton, tabla, tarjeta, titulo_vista
from web.zcommon.layout import Seccion, pagina_protegida

ROLES = ["admin", "tecnico", "empleado"]
COLS = [
    {"name": "id", "label": "ID", "field": "id", "align": "left"},
    {"name": "username", "label": "Usuario", "field": "username", "align": "left", "sortable": True},
    {"name": "role", "label": "Rol", "field": "role", "align": "left", "sortable": True},
    col_fecha("fecha_alta", "Alta", sortable=False),
    {"name": "enable", "label": "Estado", "field": "enable", "align": "center"},
    {"name": "acciones", "label": "Editar", "field": "acciones", "align": "center"},
]


async def render(app_instance):
    titulo_vista("Usuarios", "Los usuarios no se borran: se desactivan (quedan en el histórico de documentos).")

    with tarjeta():
        with ui.row().classes("w-full justify-end q-mb-md"):
            ui.button("Nuevo usuario", icon="person_add", on_click=lambda: abrir(None)).props("unelevated color=secondary")
        table = tabla(COLS, [])
        table.add_slot("body-cell-enable", """
            <q-td :props="props">
                <q-badge :color="props.row.enable ? 'green' : 'red'">{{ props.row.enable ? 'Activo' : 'Desactivado' }}</q-badge>
            </q-td>
        """)
        slot_boton(table, "acciones", "editar")
        table.on("editar", lambda e: abrir(e.args))

    with ui.dialog() as dlg, ui.card().classes("t-panel q-pa-lg").style("min-width: 420px"):
        titulo = ui.label("").classes("text-h6")
        username = ui.input("Usuario *").props(INPUT_PROPS).classes("w-full")
        password = ui.input("Contraseña", password=True, password_toggle_button=True).props(INPUT_PROPS).classes("w-full")
        ayuda = ui.label("").classes("text-caption t-faint")
        role = ui.select(ROLES, label="Rol", value="empleado").props(INPUT_PROPS).classes("w-full")
        enable = ui.switch("Activo", value=True)
        ctx: dict = {}

        async def guardar() -> None:
            datos = {"username": (username.value or "").strip(), "role": role.value, "enable": enable.value}
            if not datos["username"]:
                aviso("El usuario es obligatorio.")
                return
            if password.value:
                datos["password"] = password.value
            if ctx.get("id"):
                if ctx["id"] == app.storage.user.get("user_id") and not enable.value:
                    aviso("No puedes desactivar tu propio usuario.")
                    return
                res = await api.try_request("PUT", f"/users/{ctx['id']}", json=datos)
            else:
                if not password.value:
                    aviso("La contraseña es obligatoria para un usuario nuevo.")
                    return
                res = await api.try_request("POST", "/register", json=datos)
            if res:
                dlg.close()
                ok(f"Usuario {res['username']} guardado")
                await cargar()

        with ui.row().classes("w-full justify-end q-gutter-sm q-mt-md"):
            ui.button("Cancelar", on_click=dlg.close).props("flat")
            ui.button("Guardar", icon="save", on_click=guardar).props("unelevated color=primary")

    def abrir(u):
        ctx.clear()
        ctx["id"] = u["id"] if u else None
        titulo.text = f"Editar {u['username']}" if u else "Nuevo usuario"
        username.value = u["username"] if u else ""
        password.value = ""
        ayuda.text = "Déjala vacía para no cambiarla." if u else ""
        role.value = u["role"] if u else "empleado"
        enable.value = u["enable"] if u else True
        dlg.open()

    async def cargar() -> None:
        table.rows = await api.try_get("/users", default=[])

    await cargar()


@pagina_protegida("/usuarios", roles={"admin"})
def usuarios_page():
    return Seccion("Usuarios",
                   [("Usuarios", "lista", render)],
                   vista_inicial="lista",
                   ocultas=(),
                   )
