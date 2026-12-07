# web/dashboard/views/config.py
# Configuración del dashboard del usuario: KPI visibles, gráficos estándar y gráficos personalizados.
# Se guarda en la API (tabla dashboard_config), así que es persistente por usuario y en cualquier equipo.
from __future__ import annotations

import copy
import uuid
from datetime import date
from typing import Optional

from nicegui import ui

from web.dashboard.comun import (
    DIMENSIONES, MAX_PASTEL, PERIODOS, TIPOS_GRAFICO, cargar_config, defecto, escuchar_tema, guardar_config,
    tipos_validos,
)
from web.zcommon import api
from web.zcommon.comun import INPUT_PROPS, aviso, ok, tarjeta, titulo_vista

MAX_PERSONALIZADOS = 12


def _seccion(titulo: str, ayuda: str = "") -> None:
    ui.label(titulo).classes("text-subtitle1 text-weight-bold text-primary")
    if ayuda:
        ui.label(ayuda).classes("text-caption t-muted")


async def render(app_instance) -> None:
    escuchar_tema(app_instance, None)       # Esta vista no pinta gráficos
    titulo_vista("Configuración del dashboard",
                 "Tus preferencias se guardan en tu usuario y se aplican en cualquier equipo.")
    original = await cargar_config(app_instance)
    cfg = copy.deepcopy(original)           # Se edita una copia: solo se aplica al pulsar Guardar

    hoy = date.today()
    resumen = await api.try_get("/dashboard/resumen", default={"estados": []},
                                desde=date(hoy.year, 1, 1).isoformat(), hasta=hoy.isoformat())
    estados = {e["id"]: e["nombre"] for e in resumen["estados"] if e["enable"]}

    with tarjeta().classes("q-gutter-y-md"):
        # ---------- KPI ----------
        _seccion("Indicadores (KPI)", "Marca los indicadores que quieres ver en el panel.")
        kpis = {"total": "Total incidencias", **{f"estado:{i}": n for i, n in estados.items()}}
        checks: dict[str, ui.checkbox] = {}
        with ui.row().classes("w-full q-gutter-md"):
            for clave, nombre in kpis.items():
                checks[clave] = ui.checkbox(nombre, value=clave not in cfg["kpis_ocultos"])

        ui.separator()
        # ---------- Periodo y gráficos estándar ----------
        _seccion("Gráficos del panel")
        with ui.grid(columns=2).classes("w-full q-gutter-md"):
            with ui.column().classes("gap-1"):
                ui.label("Periodo al entrar").classes("text-caption t-muted")
                sel_periodo = ui.toggle(PERIODOS, value=cfg["periodo"]).props("no-caps unelevated toggle-color=primary")
            sel_estados = ui.select(estados, multiple=True, label="Estados en los gráficos (vacío = todos)",
                                    value=[i for i in cfg["estados_graficos"] if i in estados]) \
                .props(f"{INPUT_PROPS} use-chips clearable")
            sw_evol = ui.switch("Evolución de incidencias (barras)", value=cfg["ver_evolucion"])
            sw_apilada = ui.switch("Barras apiladas por estado", value=cfg["evolucion_apilada"])
            sw_dist = ui.switch("Incidencias por estado", value=cfg["ver_distribucion"])
            sel_tipo_dist = ui.select({"pastel": "Pastel", "barras": "Barras"}, label="Tipo del gráfico por estado",
                                      value=cfg["tipo_distribucion"]).props(INPUT_PROPS)
        sw_apilada.bind_enabled_from(sw_evol, "value")
        sel_tipo_dist.bind_enabled_from(sw_dist, "value")

        ui.separator()
        # ---------- Personalizados ----------
        with ui.row().classes("w-full items-end justify-between"):
            with ui.column().classes("gap-0"):
                _seccion("Gráficos personalizados",
                         f"Crea hasta {MAX_PERSONALIZADOS} gráficos agrupando las incidencias por el campo que quieras.")
            ui.button("Añadir gráfico", icon="add_chart", on_click=lambda: abrir(None)) \
                .props("unelevated color=secondary size=sm")
        lista = ui.column().classes("w-full q-gutter-y-sm")

        with ui.row().classes("w-full justify-end q-gutter-x-md q-mt-md"):
            ui.button("Volver al panel", icon="arrow_back", on_click=lambda: app_instance.change_view("panel")) \
                .props("flat")
            ui.button("Restablecer", icon="restart_alt", on_click=lambda: restablecer()).props("outline")
            ui.button("Guardar", icon="save", on_click=lambda: guardar()).props("unelevated color=primary")

    # ---------- Diálogo de gráfico personalizado ----------
    ctx: dict = {"id": None}
    with ui.dialog().props("persistent") as dlg, \
            ui.card().classes("t-panel q-pa-lg").style("min-width: min(560px, 94vw)"):
        dlg_titulo = ui.label("").classes("text-h6")
        inp_titulo = ui.input("Título *").props(f"{INPUT_PROPS} maxlength=80 counter").classes("w-full")
        sel_dim = ui.select(DIMENSIONES, label="Agrupar por *", value="estado").props(INPUT_PROPS).classes("w-full")
        sel_tipo = ui.select(tipos_validos("estado"), label="Tipo de gráfico *", value="pastel") \
            .props(INPUT_PROPS).classes("w-full")
        sel_g_estados = ui.select(estados, multiple=True, label="Solo estos estados (vacío = todos)", value=[]) \
            .props(f"{INPUT_PROPS} use-chips clearable").classes("w-full")
        num_limite = ui.number("Máximo de categorías (el resto se suma en «Otros»)", value=8, min=3, max=20,
                               precision=0).props(INPUT_PROPS).classes("w-full")
        aviso_pastel = ui.label(f"En pastel se muestran como máximo {MAX_PASTEL} porciones.") \
            .classes("text-caption t-faint")

        def ajustar_dialogo() -> None:
            opciones = tipos_validos(sel_dim.value or "estado")
            sel_tipo.set_options(opciones, value=sel_tipo.value if sel_tipo.value in opciones else next(iter(opciones)))
            num_limite.visible = sel_dim.value != "periodo"
            aviso_pastel.visible = num_limite.visible and sel_tipo.value == "pastel"

        sel_dim.on_value_change(ajustar_dialogo)
        sel_tipo.on_value_change(ajustar_dialogo)

        def aceptar() -> None:
            titulo = (inp_titulo.value or "").strip()
            if not titulo:
                aviso("Escribe un título para el gráfico.")
                return
            grafico = {"id": ctx["id"] or uuid.uuid4().hex[:12], "titulo": titulo, "dimension": sel_dim.value,
                       "tipo": sel_tipo.value, "estados": sorted(sel_g_estados.value or []),
                       "limite": int(num_limite.value or 8)}
            pers = cfg["personalizados"]
            idx = next((i for i, g in enumerate(pers) if g["id"] == grafico["id"]), None)
            if idx is None:
                pers.append(grafico)
            else:
                pers[idx] = grafico
            dlg.close()
            pintar_lista()

        with ui.row().classes("w-full justify-end q-gutter-sm q-mt-md"):
            ui.button("Cancelar", on_click=dlg.close).props("flat")
            ui.button("Aceptar", icon="check", on_click=aceptar).props("unelevated color=primary")

    def abrir(g: Optional[dict]) -> None:
        if g is None and len(cfg["personalizados"]) >= MAX_PERSONALIZADOS:
            aviso(f"Máximo {MAX_PERSONALIZADOS} gráficos personalizados.")
            return
        g = g or {}
        ctx["id"] = g.get("id")
        dlg_titulo.text = "Editar gráfico" if g else "Nuevo gráfico"
        inp_titulo.value = g.get("titulo", "")
        sel_dim.value = g.get("dimension", "estado")
        ajustar_dialogo()
        sel_tipo.value = g.get("tipo", next(iter(tipos_validos(sel_dim.value))))
        sel_g_estados.value = [i for i in g.get("estados", []) if i in estados]
        num_limite.value = g.get("limite", 8)
        ajustar_dialogo()
        dlg.open()

    def mover(i: int, paso: int) -> None:
        pers = cfg["personalizados"]
        j = i + paso
        if 0 <= j < len(pers):
            pers[i], pers[j] = pers[j], pers[i]
            pintar_lista()

    def quitar(i: int) -> None:
        cfg["personalizados"].pop(i)
        pintar_lista()

    def pintar_lista() -> None:
        lista.clear()
        with lista:
            if not cfg["personalizados"]:
                ui.label("Sin gráficos personalizados.").classes("t-faint text-italic")
            for i, g in enumerate(cfg["personalizados"]):
                filtro = ", ".join(estados.get(e, f"#{e}") for e in g["estados"]) or "todos los estados"
                with ui.row().classes("w-full items-center justify-between no-wrap t-row q-pa-sm rounded-borders"):
                    with ui.column().classes("gap-0"):
                        ui.label(g["titulo"]).classes("text-weight-bold t-text")
                        ui.label(f"{TIPOS_GRAFICO.get(g['tipo'], g['tipo'])} · "
                                 f"{DIMENSIONES.get(g['dimension'], g['dimension'])} · {filtro}") \
                            .classes("text-caption t-muted")
                    with ui.row().classes("no-wrap q-gutter-xs"):
                        ui.button(icon="arrow_upward", on_click=lambda i=i: mover(i, -1)) \
                            .props('flat dense round aria-label="Subir"').set_enabled(i > 0)
                        ui.button(icon="arrow_downward", on_click=lambda i=i: mover(i, 1)) \
                            .props('flat dense round aria-label="Bajar"') \
                            .set_enabled(i < len(cfg["personalizados"]) - 1)
                        ui.button(icon="edit", on_click=lambda g=g: abrir(g)) \
                            .props('flat dense round color=primary aria-label="Editar gráfico"')
                        ui.button(icon="delete", on_click=lambda i=i: quitar(i)) \
                            .props('flat dense round color=red aria-label="Quitar gráfico"')

    def leer_controles() -> None:
        cfg["kpis_ocultos"] = [c for c, chk in checks.items() if not chk.value]
        # Se conservan ocultos los KPI de estados desactivados que ya estaban ocultos
        cfg["kpis_ocultos"] += [c for c in original["kpis_ocultos"] if c not in checks]
        cfg.update(periodo=sel_periodo.value, estados_graficos=sorted(sel_estados.value or []),
                   ver_evolucion=sw_evol.value, evolucion_apilada=sw_apilada.value,
                   ver_distribucion=sw_dist.value, tipo_distribucion=sel_tipo_dist.value)

    async def guardar() -> None:
        leer_controles()
        if await guardar_config(app_instance, cfg):
            app_instance.state["dash_periodo"] = cfg["periodo"]
            ok("Configuración del dashboard guardada")
            app_instance.change_view("panel")

    async def restablecer() -> None:
        if await guardar_config(app_instance, defecto()):
            app_instance.state["dash_periodo"] = defecto()["periodo"]
            ok("Configuración restablecida")
            app_instance.change_view("config")

    pintar_lista()
