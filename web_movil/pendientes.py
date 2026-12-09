# web_movil/pendientes.py
# Buscador rápido por nº de OT y listado de incidencias pendientes (sin fecha de fin).
from __future__ import annotations

import re
from datetime import date
from typing import Optional

from nicegui import ui

from web.zcommon import api
from web_movil.comun import cabecera, contenedor, requiere_sesion


def _normalizar_ot(texto: str) -> str:
    """'2026000123' -> '2026-000123'. Cualquier otro texto se devuelve limpio tal cual."""
    t = (texto or "").strip().upper()
    if t.isdigit() and len(t) > 6 and t[:4].startswith("20"):
        return f"{t[:4]}-{t[4:]}"
    return t


def _coincide_ot(no_ot: str, buscado: str) -> bool:
    """Coincidencia exacta, o por el número final de la serie ('123' == '2026-000123')."""
    if no_ot.upper() == buscado:
        return True
    if buscado.isdigit():
        final = no_ot.rsplit("-", 1)[-1]
        return final.isdigit() and int(final) == int(buscado)
    return False


def _equipo(inc: dict) -> str:
    return " ".join(p for p in (inc.get("tipo_equipo_nombre"), inc.get("marca_nombre"), inc.get("modelo")) if p)


def _item_incidencia(inc: dict) -> None:
    destino = f"/incidencia/{inc['id']}"
    with ui.item(on_click=lambda: ui.navigate.to(destino)).classes("t-panel m-item") \
            .props(f'aria-label="OT {inc["no_ot"]}, {inc.get("cliente_nombre") or ""}"'):
        with ui.item_section():
            with ui.row().classes("items-center gap-2"):
                ui.label(inc["no_ot"]).classes("m-ot")
                if inc.get("hotline"):
                    ui.badge("Hotline", color="deep-orange")
            ui.label(inc.get("cliente_nombre") or "Sin cliente").classes("text-weight-medium")
            if _equipo(inc):
                ui.label(_equipo(inc)).classes("t-muted text-body2")
            with ui.row().classes("items-center gap-2 q-mt-xs"):
                ui.badge(inc.get("estado_nombre") or "—", color="primary").classes("q-px-sm")
                ui.label(f"Desde {inc.get('fecha_inicio') or '—'}").classes("t-faint text-caption")
        with ui.item_section().props("side"):
            ui.icon("chevron_right", size="md")


@ui.page("/pendientes")
async def pagina_pendientes():
    if not requiere_sesion():
        return
    cabecera("Incidencias")

    async def buscar() -> None:
        buscado = _normalizar_ot(inp_ot.value)
        if not buscado:
            await pintar_pendientes()
            return
        resultados = await api.try_get("/incidencias", default=[], search=buscado, limit=50)
        exactas = [i for i in resultados if _coincide_ot(i["no_ot"], buscado)]
        if len(exactas) == 1:
            ui.navigate.to(f"/incidencia/{exactas[0]['id']}")
            return
        if exactas:
            # Mismo número en años distintos: primero el año en curso
            anio = str(date.today().year)
            resultados = sorted(exactas, key=lambda i: not i["no_ot"].startswith(anio))
        pintar_lista(resultados, f"Resultados para «{buscado}» ({len(resultados)})",
                     "No se ha encontrado ninguna incidencia con ese número.")

    def cambiar_teclado() -> None:
        # Teclado numérico por defecto (más rápido); el botón permite letras para OT antiguas
        numerico = inp_ot.props.get("inputmode") == "numeric"
        inp_ot.props(f'inputmode={"text" if numerico else "numeric"}')
        btn_teclado.props(f'icon={"dialpad" if numerico else "keyboard"}')
        inp_ot.run_method("focus")

    async def recargar() -> None:
        inp_ot.set_value("")
        await pintar_pendientes()

    with contenedor():
        with ui.card().classes("t-panel m-tarjeta w-full"):
            ui.label("Buscar por nº de OT").classes("text-subtitle1 text-weight-bold")
            with ui.row().classes("w-full items-start no-wrap gap-2"):
                inp_ot = ui.input(placeholder="Ej.: 123 o 2026-000123").props(
                    'outlined clearable inputmode=numeric enterkeyhint=search autocomplete=off '
                    'aria-label="Número de OT"').classes("col").on("keydown.enter", buscar) \
                    .on("clear", buscar)
                btn_teclado = ui.button(icon="keyboard", on_click=cambiar_teclado) \
                    .props('flat round aria-label="Cambiar entre teclado numérico y de letras"')
            ui.button("Buscar", icon="search", on_click=buscar).props("unelevated color=primary") \
                .classes("m-btn w-full")

        with ui.row().classes("w-full items-center justify-between"):
            titulo = ui.label("").classes("text-subtitle1 text-weight-bold").props('aria-live="polite"')
            ui.button(icon="refresh", on_click=lambda: (inp_ot.set_value(""), pintar_pendientes())) \
                .props('flat round aria-label="Recargar pendientes"')
        lista = ui.list().classes("w-full")

    def pintar_lista(incidencias: list, texto: str, vacio: str) -> None:
        titulo.text = texto
        lista.clear()
        with lista:
            if not incidencias:
                ui.label(vacio).classes("t-faint text-italic q-pa-md")
            for inc in incidencias:
                _item_incidencia(inc)

    async def pintar_pendientes(_: Optional[object] = None) -> None:
        pendientes = await api.try_get("/incidencias", default=[], pendientes=True, limit=300)
        pintar_lista(pendientes, f"Pendientes ({len(pendientes)})", "No hay incidencias pendientes.")

    await pintar_pendientes()
