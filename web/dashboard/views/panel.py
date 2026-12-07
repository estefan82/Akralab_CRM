# web/dashboard/views/panel.py
# Panel del dashboard: filtro de periodo, KPI por estado, evolución, distribución y gráficos personalizados.
from __future__ import annotations

import asyncio
import calendar
from datetime import date
from typing import Callable, Optional

from nicegui import ui

from api.schemas import parse_flex_date
from web.dashboard.comun import (
    MAX_PASTEL, MESES, PERIODOS, cargar_config, escuchar_tema, guardar_config, tema,
)
from web.zcommon import api
from web.zcommon.comun import INPUT_PROPS, aviso, fecha_ui, input_fecha, num, tarjeta, titulo_vista
from web.zcommon.graficos import (
    Paleta, alto_barras, opciones_barras, opciones_evolucion, opciones_pastel,
)

ESCALA_TEXTO = {"dia": "por días", "mes": "por meses", "anio": "por años"}
_GRID_KPI = "display:grid; grid-template-columns:repeat(auto-fill, minmax(170px, 1fr)); gap:12px;"
# Flex con reparto: cada tarjeta mide al menos 440 px (o el ancho disponible en móvil) y crece para llenar la fila
_FILA_GRAFICOS = "display:flex; flex-wrap:wrap; gap:16px;"
_TARJETA_FLEX = "flex: 1 1 440px; min-width: min(100%, 440px); max-width: 100%;"


# =====================================================================
# PERIODO
# =====================================================================
def _rango(st: dict) -> Optional[tuple[date, date, str, str]]:
    """(desde, hasta, escala, texto) según el modo de periodo. None si el rango manual no es válido."""
    modo, anio, mes = st["dash_periodo"], int(st["dash_anio"]), int(st["dash_mes"])
    if modo == "anio":
        return date(anio, 1, 1), date(anio, 12, 31), "mes", f"Año {anio}"
    if modo == "mes":
        ultimo = calendar.monthrange(anio, mes)[1]
        return date(anio, mes, 1), date(anio, mes, ultimo), "dia", f"{MESES[mes - 1]} {anio}"
    d, h = parse_flex_date(st["dash_desde"]), parse_flex_date(st["dash_hasta"])
    if d is None or h is None or d > h:
        return None
    dias = (h - d).days
    escala = "dia" if dias <= 62 else "mes" if dias <= 1100 else "anio"
    return d, h, escala, f"{fecha_ui(d)} – {fecha_ui(h)}"


# =====================================================================
# PIEZAS DE UI
# =====================================================================
def _kpi(nombre: str, valor: int, total: int, color: Optional[str] = None) -> None:
    with ui.card().classes("t-panel shadow-0 q-pa-md gap-1"):
        with ui.row().classes("items-center no-wrap gap-2 w-full"):
            if color:
                # Marca de identidad del estado: mismo color que en los gráficos
                ui.element("span").style(f"width:10px; height:10px; border-radius:3px; background:{color}; flex:none")
            ui.label(nombre).classes("text-caption text-weight-medium t-muted ellipsis")
        ui.label(num(valor, 0)).classes("t-text") \
            .style("font-size:28px; font-weight:600; line-height:1.15; font-variant-numeric:tabular-nums")
        pct = f"{num(valor * 100 / total, 1)} % del total" if total and color else "incidencias"
        ui.label(pct).classes("text-caption t-faint")


def _tarjeta_grafico(titulo: str, subtitulo: str, opciones: Optional[dict], alto: int, columnas: list, filas: list,
                     ancho_completo: bool = False, acciones: Optional[Callable[[], None]] = None) -> None:
    """Tarjeta con gráfico y vista alternativa en tabla (accesible y sin depender del color)."""
    estilo = "flex: 1 1 100%; max-width: 100%;" if ancho_completo else _TARJETA_FLEX
    with ui.card().classes("t-panel shadow-0 q-pa-md gap-2").style(estilo):
        with ui.row().classes("w-full items-start justify-between no-wrap"):
            with ui.column().classes("gap-0"):
                ui.label(titulo).classes("text-subtitle1 text-weight-bold t-text")
                if subtitulo:
                    ui.label(subtitulo).classes("text-caption t-muted")
            with ui.row().classes("items-center no-wrap gap-1"):
                if acciones:
                    acciones()
                btn = ui.button(icon="table_rows").props('flat dense round aria-label="Ver datos en tabla"')
                ui.tooltip("Ver / ocultar tabla").props("delay=400")
        if opciones is None:
            ui.label("Sin incidencias en el periodo.").classes("t-faint text-italic q-py-xl self-center")
            btn.disable()
            return
        grafico = ui.echart(opciones).classes("w-full").style(f"height:{alto}px")
        tabla = ui.table(columns=columnas, rows=filas, row_key="_k").props("dense flat").classes("w-full")
        tabla.visible = False

        def alternar() -> None:
            tabla.visible = not tabla.visible
            grafico.visible = not tabla.visible
            btn.props(f'icon={"insights" if tabla.visible else "table_rows"}')

        btn.on_click(alternar)


def _col(name: str, label: str, align: str = "left") -> dict:
    return {"name": name, "label": label, "field": name, "align": align, "sortable": True}


def _tabla_evolucion(datos: dict) -> tuple[list, list]:
    series = datos.get("series", [])
    columnas = [_col("periodo", "Periodo")] + [_col(f"s{s['id']}", s["nombre"], "right") for s in series] \
        + [_col("total", "Total", "right")]
    filas = []
    for i, periodo in enumerate(datos.get("periodos", [])):
        fila = {"_k": i, "periodo": periodo, **{f"s{s['id']}": s["valores"][i] for s in series}}
        fila["total"] = sum(s["valores"][i] for s in series)
        filas.append(fila)
    return columnas, filas


def _tabla_distribucion(datos: dict, etiqueta: str) -> tuple[list, list]:
    total = datos.get("total") or 0
    items = list(datos.get("items", [])) + ([{"nombre": "Otros", "total": datos["otros"]}] if datos.get("otros") else [])
    filas = [{"_k": i, "nombre": it["nombre"], "total": it["total"],
              "pct": f"{num(it['total'] * 100 / total, 1)} %" if total else "—"} for i, it in enumerate(items)]
    return [_col("nombre", etiqueta), _col("total", "Incidencias", "right"), _col("pct", "%", "right")], filas


def _hay_datos_evolucion(datos: Optional[dict]) -> bool:
    return bool(datos) and any(any(s["valores"]) for s in datos.get("series", []))


# =====================================================================
# VISTA
# =====================================================================
async def render(app_instance) -> None:
    st = app_instance.state
    cfg = await cargar_config(app_instance)
    hoy = date.today()
    # El periodo elegido se mantiene al cambiar de vista; al entrar, el del usuario (por defecto: año actual)
    st.setdefault("dash_periodo", cfg["periodo"])
    st.setdefault("dash_anio", hoy.year)
    st.setdefault("dash_mes", hoy.month)
    st.setdefault("dash_desde", fecha_ui(date(hoy.year, hoy.month, 1)))
    st.setdefault("dash_hasta", fecha_ui(hoy))

    with ui.row().classes("w-full items-start justify-between no-wrap"):
        with ui.column().classes("gap-0"):
            titulo_vista("Dashboard", "Incidencias según su fecha de inicio.")
        ui.button("Configurar", icon="tune", on_click=lambda: app_instance.change_view("config")) \
            .props("flat no-caps color=primary")

    # ---------- Filtros (una sola fila sobre los gráficos) ----------
    with tarjeta().classes("q-pa-md q-mb-md"):
        with ui.row().classes("w-full items-center gap-3"):
            sel_periodo = ui.toggle(PERIODOS, value=st["dash_periodo"]).props("no-caps unelevated toggle-color=primary")
            sel_anio = ui.select(list(range(hoy.year - 6, hoy.year + 2)), label="Año", value=st["dash_anio"]) \
                .props(INPUT_PROPS).classes("w-28")
            sel_mes = ui.select({i + 1: m for i, m in enumerate(MESES)}, label="Mes", value=st["dash_mes"]) \
                .props(INPUT_PROPS).classes("w-36")
            inp_desde = input_fecha("Desde", st["dash_desde"]).classes("w-40")
            inp_hasta = input_fecha("Hasta", st["dash_hasta"]).classes("w-40")
            sel_estados = ui.select({}, multiple=True, label="Estados en gráficos (vacío = todos)",
                                    value=list(cfg["estados_graficos"])) \
                .props(f"{INPUT_PROPS} use-chips clearable").classes("col-grow").style("min-width: 260px")

    def visibilidad() -> None:
        modo = sel_periodo.value
        sel_anio.visible = modo in ("anio", "mes")
        sel_mes.visible = modo == "mes"
        inp_desde.visible = inp_hasta.visible = modo == "rango"

    contenedor = ui.column().classes("w-full gap-4")

    async def pintar() -> None:
        rango = _rango(st)
        contenedor.clear()
        if rango is None:
            with contenedor:
                ui.label("Indica un rango de fechas válido (desde ≤ hasta).").classes("t-faint text-italic")
            return
        d, h, escala, texto = rango
        p = Paleta(tema(app_instance))
        fechas = {"desde": d.isoformat(), "hasta": h.isoformat()}
        estados_filtro = list(cfg["estados_graficos"])
        personalizados = list(cfg["personalizados"])

        # Todas las consultas en paralelo
        peticiones = [api.try_get("/dashboard/resumen", default=None, **fechas),
                      api.try_get("/dashboard/evolucion", default=None, escala=escala, estados=estados_filtro, **fechas),
                      api.try_get("/dashboard/distribucion", default=None, dimension="estado",
                                  estados=estados_filtro, **fechas)]
        for g in personalizados:
            if g["dimension"] == "periodo":
                peticiones.append(api.try_get("/dashboard/evolucion", default=None, escala=escala,
                                              estados=g["estados"], **fechas))
            else:
                limite = min(g["limite"], MAX_PASTEL) if g["tipo"] == "pastel" else g["limite"]
                peticiones.append(api.try_get("/dashboard/distribucion", default=None, dimension=g["dimension"],
                                              estados=g["estados"], limite=limite, **fechas))
        resumen, evolucion, distribucion, *datos_pers = await asyncio.gather(*peticiones)
        if resumen is None:
            return

        # Color fijo por estado: su posición en el catálogo (no cambia al filtrar)
        colores = {e["id"]: i for i, e in enumerate(resumen["estados"])}
        visibles = [e for e in resumen["estados"] if e["enable"] or e["total"]]
        sel_estados.set_options({e["id"]: e["nombre"] for e in visibles},
                                value=[i for i in sel_estados.value or [] if i in colores])
        ocultos = set(cfg["kpis_ocultos"])
        total = resumen["total"]

        with contenedor:
            # ---------- KPI ----------
            with ui.element("div").classes("w-full").style(_GRID_KPI):
                if "total" not in ocultos:
                    _kpi("Total incidencias", total, total)
                for e in visibles:
                    if f"estado:{e['id']}" not in ocultos:
                        _kpi(e["nombre"], e["total"], total, p.color(colores[e["id"]]))

            # ---------- Gráficos ----------
            with ui.element("div").classes("w-full").style(_FILA_GRAFICOS):
                if cfg["ver_evolucion"]:
                    columnas, filas = _tabla_evolucion(evolucion or {})
                    opciones = opciones_evolucion(evolucion, colores, p, "barras", cfg["evolucion_apilada"]) \
                        if _hay_datos_evolucion(evolucion) else None
                    _tarjeta_grafico("Evolución de incidencias", f"{texto} · {ESCALA_TEXTO[escala]}", opciones, 340,
                                     columnas, filas, ancho_completo=True)

                if cfg["ver_distribucion"]:
                    def acciones_distribucion() -> None:
                        ui.toggle({"pastel": "Pastel", "barras": "Barras"}, value=cfg["tipo_distribucion"],
                                  on_change=lambda e: cambiar_tipo_distribucion(e.value)) \
                            .props("dense no-caps unelevated size=sm toggle-color=primary")

                    datos = distribucion or {}
                    opciones = None
                    if datos.get("total"):
                        opciones = opciones_pastel(datos, p, colores) if cfg["tipo_distribucion"] == "pastel" \
                            else opciones_barras(datos, p, colores)
                    alto = 320 if cfg["tipo_distribucion"] == "pastel" else alto_barras(datos)
                    columnas, filas = _tabla_distribucion(datos, "Estado")
                    _tarjeta_grafico("Incidencias por estado", texto, opciones, alto, columnas, filas,
                                     acciones=acciones_distribucion)

                for g, datos in zip(personalizados, datos_pers):
                    datos = datos or {}
                    if g["dimension"] == "periodo":
                        opciones = opciones_evolucion(datos, colores, p, "lineas" if g["tipo"] == "lineas" else "barras",
                                                      apilada=True) if _hay_datos_evolucion(datos) else None
                        columnas, filas = _tabla_evolucion(datos)
                        alto, sub = 320, f"{texto} · {ESCALA_TEXTO[escala]}"
                    else:
                        fijos = colores if g["dimension"] == "estado" else None
                        opciones = None
                        if datos.get("total"):
                            opciones = opciones_pastel(datos, p, fijos) if g["tipo"] == "pastel" \
                                else opciones_barras(datos, p, fijos)
                        columnas, filas = _tabla_distribucion(datos, g["titulo"])
                        alto, sub = (320 if g["tipo"] == "pastel" else alto_barras(datos)), texto
                    _tarjeta_grafico(g["titulo"], sub, opciones, alto, columnas, filas)

            if not cfg["ver_evolucion"] and not cfg["ver_distribucion"] and not personalizados:
                ui.label("No hay gráficos activos. Actívalos en Configuración.").classes("t-faint text-italic")

    # ---------- Cambios de filtros ----------
    async def cambiar_tipo_distribucion(valor: str) -> None:
        if valor and valor != cfg["tipo_distribucion"]:
            cfg["tipo_distribucion"] = valor
            await guardar_config(app_instance, cfg)
            await pintar()

    async def al_cambiar_periodo() -> None:
        st["dash_periodo"] = sel_periodo.value
        visibilidad()
        if cfg["periodo"] != sel_periodo.value:    # El último periodo usado queda como preferencia del usuario
            cfg["periodo"] = sel_periodo.value
            await guardar_config(app_instance, cfg)
        await pintar()

    async def al_cambiar_fecha() -> None:
        st.update(dash_anio=sel_anio.value or hoy.year, dash_mes=sel_mes.value or hoy.month,
                  dash_desde=inp_desde.value, dash_hasta=inp_hasta.value)
        if st["dash_periodo"] == "rango" and _rango(st) is None:
            if parse_flex_date(inp_desde.value) and parse_flex_date(inp_hasta.value):
                aviso("La fecha 'desde' no puede ser posterior a 'hasta'.")
            return                       # Fecha a medio escribir: se espera a que esté completa
        await pintar()

    async def al_cambiar_estados() -> None:
        nuevos = sorted(sel_estados.value or [])
        if nuevos != sorted(cfg["estados_graficos"]):
            cfg["estados_graficos"] = nuevos
            await guardar_config(app_instance, cfg)
            await pintar()

    sel_periodo.on_value_change(al_cambiar_periodo)
    for control in (sel_anio, sel_mes, inp_desde, inp_hasta):
        control.on_value_change(al_cambiar_fecha)
    sel_estados.on_value_change(al_cambiar_estados)

    visibilidad()
    escuchar_tema(app_instance, pintar)
    await pintar()
