# web/zcommon/graficos.py
# Opciones de ECharts (ui.echart) para el dashboard, con paleta categórica accesible en claro y oscuro.
# Reglas: el color sigue a la entidad (estado), nunca a su posición; huecos de superficie entre barras
# apiladas; rejilla y ejes discretos; leyenda siempre que haya >= 2 series; el texto nunca va en color de serie.
from __future__ import annotations

from typing import Optional

from nicegui import ui

from web.zcommon.tema import COOKIE

# Paleta categórica de 8 posiciones en orden fijo (validada para daltonismo por pares adyacentes).
# En claro, aqua / amarillo / magenta quedan < 3:1 sobre blanco: por eso cada gráfico lleva leyenda,
# tooltip con valores y vista de tabla.
_SERIES = {
    "light": ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"],
    "dark": ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#0ca30c", "#9085e9", "#e66767"],
}
# Tinta y cromo del gráfico, alineados con las variables --t-* de tema.py
_TINTA = {
    "light": {"superficie": "#ffffff", "texto": "#1c2228", "suave": "#47515b", "rejilla": "#e1e0d9",
              "eje": "#c3c2b7", "neutro": "#898781"},
    "dark": {"superficie": "#2b3138", "texto": "#e6e9ed", "suave": "#b8c0c8", "rejilla": "#3a424b",
             "eje": "#4a535d", "neutro": "#898781"},
}
FUENTE = 'system-ui, -apple-system, "Segoe UI", sans-serif'
NOMBRES_NEUTROS = {"Otros", "Sin asignar"}


def tema_actual() -> str:
    """Tema del navegador (cookie de tema.py). Sin cookie se usa el oscuro, igual que tema.py."""
    try:
        valor = ui.context.client.request.cookies.get(COOKIE)
    except (AttributeError, RuntimeError):
        valor = None
    return valor if valor in ("light", "dark") else "dark"


class Paleta:
    """Colores de un tema. `color(i)` da la posición i de la paleta (fuera de rango -> gris neutro)."""

    def __init__(self, tema: str) -> None:
        self.tema = tema if tema in _SERIES else "dark"
        self.series = _SERIES[self.tema]
        self.t = _TINTA[self.tema]

    def color(self, posicion: Optional[int]) -> str:
        if posicion is None or not 0 <= posicion < len(self.series):
            return self.t["neutro"]
        return self.series[posicion]


# =====================================================================
# PIEZAS COMUNES
# =====================================================================
def _base(p: Paleta, leyenda: bool) -> dict:
    t = p.t
    opciones = {
        "backgroundColor": "transparent",
        "textStyle": {"fontFamily": FUENTE, "color": t["suave"]},
        "tooltip": {"backgroundColor": t["superficie"], "borderColor": t["rejilla"],
                    "textStyle": {"color": t["texto"], "fontFamily": FUENTE}, "confine": True},
        "animationDuration": 300,
    }
    if leyenda:
        opciones["legend"] = {"type": "scroll", "bottom": 0, "icon": "roundRect", "itemWidth": 10,
                              "itemHeight": 10, "textStyle": {"color": t["texto"]},
                              "pageTextStyle": {"color": t["suave"]}}
    return opciones


def _eje_categoria(p: Paleta, datos: list, **extra) -> dict:
    t = p.t
    return {"type": "category", "data": datos, "axisLine": {"lineStyle": {"color": t["eje"]}},
            "axisTick": {"show": False}, "axisLabel": {"color": t["suave"], "hideOverlap": True}, **extra}


def _eje_valor(p: Paleta) -> dict:
    t = p.t
    return {"type": "value", "minInterval": 1, "axisLabel": {"color": t["suave"]},
            "splitLine": {"lineStyle": {"color": t["rejilla"], "width": 1}}}


# =====================================================================
# EVOLUCIÓN TEMPORAL: barras (apiladas o agrupadas) o líneas, una serie por estado
# =====================================================================
def opciones_evolucion(datos: dict, colores: dict[int, int], p: Paleta, tipo: str = "barras",
                       apilada: bool = True) -> dict:
    """datos = respuesta de /dashboard/evolucion; colores = {id_estado: posición en la paleta}."""
    series_api = datos.get("series", [])
    varias = len(series_api) > 1
    opciones = _base(p, leyenda=varias)
    opciones["tooltip"].update({"trigger": "axis", "axisPointer": {"type": "shadow" if tipo == "barras" else "line"}})
    opciones["grid"] = {"left": 8, "right": 16, "top": 16, "bottom": 40 if varias else 8, "containLabel": True}
    opciones["xAxis"] = _eje_categoria(p, datos.get("periodos", []))
    opciones["yAxis"] = _eje_valor(p)
    series = []
    for s in series_api:
        color = p.color(colores.get(s["id"]))
        serie = {"name": s["nombre"], "data": s["valores"], "itemStyle": {"color": color}, "emphasis": {"focus": "series"}}
        if tipo == "lineas":
            serie.update(type="line", symbol="circle", symbolSize=8, showSymbol=len(s["valores"]) <= 40,
                         lineStyle={"width": 2})
        else:
            serie.update(type="bar", barMaxWidth=28)
            if apilada:
                # Hueco de superficie de 2 px entre segmentos apilados
                serie["stack"] = "total"
                serie["itemStyle"].update(borderColor=p.t["superficie"], borderWidth=1)
            else:
                serie["itemStyle"]["borderRadius"] = [4, 4, 0, 0]
        series.append(serie)
    opciones["series"] = series
    return opciones


# =====================================================================
# DISTRIBUCIÓN POR CATEGORÍA: pastel (anillo) o barras horizontales
# =====================================================================
def _items(datos: dict) -> list[dict]:
    items = list(datos.get("items", []))
    if datos.get("otros"):
        items.append({"clave": None, "nombre": "Otros", "total": datos["otros"]})
    return items


def colores_por_clave(items: list[dict], colores_fijos: Optional[dict] = None) -> list[Optional[int]]:
    """Posición de paleta de cada categoría. Con colores_fijos (estados) se respeta el color de la entidad;
    si no, se reparte por clave ordenada (no por ranking) para que el color no dependa del recuento."""
    if colores_fijos is not None:
        return [None if i["nombre"] in NOMBRES_NEUTROS else colores_fijos.get(i["clave"]) for i in items]
    claves = sorted({str(i["clave"]) for i in items if i["nombre"] not in NOMBRES_NEUTROS})
    return [None if i["nombre"] in NOMBRES_NEUTROS else claves.index(str(i["clave"])) for i in items]


def opciones_pastel(datos: dict, p: Paleta, colores_fijos: Optional[dict] = None) -> dict:
    items = _items(datos)
    posiciones = colores_por_clave(items, colores_fijos)
    if colores_fijos is not None:
        # Estados: mismo orden que los KPI y la leyenda de la evolución (orden del catálogo)
        orden = sorted(range(len(items)), key=lambda i: (posiciones[i] is None, posiciones[i] or 0))
        items, posiciones = [items[i] for i in orden], [posiciones[i] for i in orden]
    opciones = _base(p, leyenda=len(items) > 1)
    if "legend" in opciones:
        # Leyenda vertical a la derecha: cabe entera sin paginar
        opciones["legend"].update({"orient": "vertical", "right": 0, "top": "middle", "bottom": None})
    opciones["tooltip"].update({"trigger": "item", "formatter": "{b}: {c} ({d}%)"})
    opciones["series"] = [{
        "type": "pie", "radius": ["45%", "72%"], "center": ["36%", "50%"], "avoidLabelOverlap": True,
        "itemStyle": {"borderColor": p.t["superficie"], "borderWidth": 2, "borderRadius": 4},
        # Etiquetas selectivas: solo porciones de más de ~4 %; el resto, en tooltip y tabla
        "minShowLabelAngle": 15,
        "label": {"color": p.t["texto"], "formatter": "{d}%", "fontSize": 12},
        "labelLine": {"lineStyle": {"color": p.t["eje"]}},
        "data": [{"name": i["nombre"], "value": i["total"], "itemStyle": {"color": p.color(pos)}}
                 for i, pos in zip(items, posiciones) if i["total"]],
    }]
    return opciones


def opciones_barras(datos: dict, p: Paleta, colores_fijos: Optional[dict] = None) -> dict:
    """Barras horizontales (nombres largos legibles). Una sola medida: sin leyenda, el eje nombra cada barra.
    Con colores_fijos (estados) cada barra lleva el color de su estado, igual que en los KPI."""
    items = list(reversed(_items(datos)))          # La mayor arriba
    posiciones = colores_por_clave(items, colores_fijos) if colores_fijos is not None else [0] * len(items)
    opciones = _base(p, leyenda=False)
    opciones["tooltip"].update({"trigger": "axis", "axisPointer": {"type": "shadow"}})
    opciones["grid"] = {"left": 8, "right": 40, "top": 8, "bottom": 8, "containLabel": True}
    opciones["yAxis"] = _eje_categoria(p, [i["nombre"] for i in items],
                                       axisLabel={"color": p.t["suave"], "width": 140, "overflow": "truncate"})
    opciones["xAxis"] = _eje_valor(p)
    opciones["series"] = [{
        "type": "bar", "name": "Incidencias", "barMaxWidth": 22,
        "label": {"show": True, "position": "right", "color": p.t["texto"]},
        "data": [{"value": i["total"], "itemStyle": {"color": p.color(pos), "borderRadius": [0, 4, 4, 0]}}
                 for i, pos in zip(items, posiciones)],
    }]
    return opciones


def alto_barras(datos: dict) -> int:
    """Alto del gráfico de barras horizontales según el nº de categorías."""
    n = len(datos.get("items", [])) + (1 if datos.get("otros") else 0)
    return max(220, min(560, 40 + n * 32))
