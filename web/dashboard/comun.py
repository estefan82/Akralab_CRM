# web/dashboard/comun.py
# Constantes y acceso a la configuración del dashboard (persistente por usuario en la API).
from __future__ import annotations

from nicegui import ui

from api.schemas import DashboardConfigSchema
from web.zcommon import api
from web.zcommon.graficos import tema_actual

DIMENSIONES = {
    "estado": "Estado",
    "periodo": "Periodo (evolución en el tiempo)",
    "tipo_incidencia": "Tipo de incidencia",
    "taller": "Taller",
    "tipo_equipo": "Tipo de equipo",
    "marca": "Marca",
    "estado_equipo": "Estado del equipo",
    "cliente": "Cliente",
    "te_ti": "TE / TI",
    "fi_fe": "FI / FE",
    "hotline": "Hotline",
}
TIPOS_GRAFICO = {"barras": "Barras", "pastel": "Pastel", "lineas": "Líneas"}
PERIODOS = {"anio": "Año", "mes": "Mes", "rango": "Rango"}
MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre",
         "Noviembre", "Diciembre"]
MAX_PASTEL = 8          # Más porciones no se distinguen: el resto se suma en "Otros"


def tipos_validos(dimension: str) -> dict:
    """Líneas solo tiene sentido en el tiempo; pastel solo para partes de un todo (no en el tiempo)."""
    if dimension == "periodo":
        return {k: v for k, v in TIPOS_GRAFICO.items() if k != "pastel"}
    return {k: v for k, v in TIPOS_GRAFICO.items() if k != "lineas"}


def defecto() -> dict:
    return DashboardConfigSchema().model_dump()


async def cargar_config(app_instance) -> dict:
    """Config del usuario, cacheada en el state de la sección para no pedirla en cada cambio de vista."""
    if "dash_cfg" not in app_instance.state:
        cfg = await api.try_get("/dashboard/config", default=None)
        app_instance.state["dash_cfg"] = {**defecto(), **(cfg or {})}
    return app_instance.state["dash_cfg"]


async def guardar_config(app_instance, cfg: dict) -> bool:
    res = await api.try_request("PUT", "/dashboard/config", json=cfg)
    if res is None:
        return False
    app_instance.state["dash_cfg"] = {**defecto(), **res}
    return True


def tema(app_instance) -> str:
    """Tema actual: el de la cookie al cargar la página y, después, el que avisa tema.py al alternarlo."""
    return app_instance.state.setdefault("dash_tema", tema_actual())


def escuchar_tema(app_instance, al_cambiar) -> None:
    """Registra una sola vez por página el aviso de cambio de tema y llama a la vista activa."""
    app_instance.state["dash_al_cambiar_tema"] = al_cambiar
    if app_instance.state.get("dash_tema_escuchando"):
        return
    app_instance.state["dash_tema_escuchando"] = True

    async def _cambio(e) -> None:
        valor = e.args[0] if isinstance(e.args, (list, tuple)) and e.args else e.args
        if valor in ("light", "dark") and valor != app_instance.state.get("dash_tema"):
            app_instance.state["dash_tema"] = valor
            funcion = app_instance.state.get("dash_al_cambiar_tema")
            if funcion:
                await funcion()

    ui.on("akralab_tema", _cambio)
