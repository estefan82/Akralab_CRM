# web/zcommon/comun.py
# Utilidades de UI compartidas: formato, notificaciones, estados y campos de formulario.
from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Any, Optional

from nicegui import ui

from api.schemas import (
    FMT_FECHA, format_date_global, format_date_to_str, parse_flex_date, parse_flex_datetime,
)

INPUT_PROPS = "outlined dense"

# Colores Quasar por estado (todos los documentos)
COLORES_ESTADO = {
    "BORRADOR": "grey", "ENVIADO": "blue", "ACEPTADO": "green", "RECHAZADO": "red", "CADUCADO": "brown",
    "PENDIENTE": "orange", "EN_CURSO": "blue", "SERVIDO_PARCIAL": "amber-8", "SERVIDO": "green",
    "ENTREGADO": "teal", "FACTURADO": "green", "PAGADA": "green",
    "RECIBIDO_PARCIAL": "amber-8", "RECIBIDO": "green",
    "ANULADO": "red", "ANULADA": "red",
}


def texto_estado(estado: Optional[str]) -> str:
    return (estado or "").replace("_", " ").capitalize()


def ok(msg: str) -> None:
    ui.notify(msg, type="positive", position="bottom-right")


def aviso(msg: str) -> None:
    ui.notify(msg, type="warning", position="bottom-right")


def eur(v: Any) -> str:
    try:
        return f"{float(v or 0):,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError):
        return "0,00 €"


def num(v: Any, dec: int = 2) -> str:
    try:
        return f"{float(v or 0):,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError):
        return "0"


def s(v: Any) -> str:
    """None -> '' para inputs."""
    return "" if v is None else str(v)


# =====================================================================
# FECHAS
#   - Formato API <-> web: format_date_global de api/schemas.py (único sitio donde se define).
#     Aquí no se asume ninguno: se parsea con parse_flex_* y se envía con format_date_to_str.
#   - Formato de pantalla: también format_date_global (+ ' hh:mm' si lleva hora). La máscara del input,
#     el placeholder y el calendario se derivan de él, así que no hay ningún formato fijo en la web.
# =====================================================================
FMT_UI = FMT_FECHA                                   # strftime para mostrar fechas
FMT_UI_HORA = f"{FMT_FECHA} %H:%M"                   # strftime para mostrar fecha + hora
FMT_UI_RELOJ = f"{FMT_FECHA} - %H:%M:%S"             # strftime del reloj del footer
MASCARA_FECHA = re.sub(r"[YMD]", "#", format_date_global)                    # p. ej. '##/##/####' (input Quasar)
PLACEHOLDER_FECHA = (format_date_global.replace("YYYY", "aaaa")              # p. ej. 'dd/mm/aaaa'
                     .replace("MM", "mm").replace("DD", "dd"))

# Formateador y ordenación JS para columnas de ui.table. El valor del row llega en format_date_global
# (YYYY-MM-DD, DD-MM-YYYY o DD/MM/YYYY, con hora opcional): se normaliza a clave ISO para ordenar
# y se muestra en format_date_global [hh:mm].
_JS_ISO = ("const iso = v => { if (!v) return ''; const s = String(v);"
           " let m = s.match(/^(\\d{4})-(\\d{1,2})-(\\d{1,2})(?:[ T](\\d{1,2}):(\\d{2}))?/);"
           " if (m) return [m[1], m[2].padStart(2,'0'), m[3].padStart(2,'0'), m[4] ? m[4].padStart(2,'0') : '', m[5] || ''];"
           " m = s.match(/^(\\d{1,2})[-\\/](\\d{1,2})[-\\/](\\d{4})(?:[ T](\\d{1,2}):(\\d{2}))?/);"
           " if (m) return [m[3], m[2].padStart(2,'0'), m[1].padStart(2,'0'), m[4] ? m[4].padStart(2,'0') : '', m[5] || ''];"
           " return null; };")
# Plantilla JS de salida: p[0]=año, p[1]=mes, p[2]=día
_JS_PLANTILLA = format_date_global.replace("YYYY", "${p[0]}").replace("MM", "${p[1]}").replace("DD", "${p[2]}")
_JS_FECHA = ("v => { " + _JS_ISO + " const p = iso(v); if (!p) return v || '';"
             " return `" + _JS_PLANTILLA + "` + (p[3] ? ` ${p[3]}:${p[4]}` : ''); }")
_JS_SORT_FECHA = ("(a, b) => { " + _JS_ISO + " const k = v => { const p = iso(v); return p ? p.join('') : ''; };"
                  " return k(a).localeCompare(k(b)); }")


def fecha_ui(v: Any) -> str:
    """date/datetime o texto en cualquier formato de la API -> texto de pantalla en format_date_global [hh:mm].
    Valores no reconocibles se devuelven tal cual."""
    if v is None or v == "":
        return ""
    dt = parse_flex_datetime(v)
    if dt is None:
        return str(v)
    con_hora = isinstance(v, datetime) or (isinstance(v, str) and len(v.strip()) > 10)
    return dt.strftime(FMT_UI_HORA if con_hora else FMT_UI)


def fecha_api(v: Any) -> Optional[str]:
    """Texto del input (o cualquier formato reconocible) -> texto en format_date_global para enviar a la API.
    Vacía o no válida -> None."""
    return format_date_to_str(parse_flex_date(v))


def hoy_api(dias: int = 0) -> str:
    """Fecha de hoy (+/- días) en format_date_global, para valores por defecto."""
    return format_date_to_str(date.today() + timedelta(days=dias))


def col_fecha(name: str, label: str = "Fecha", field: Optional[str] = None, align: str = "center",
              sortable: bool = True) -> dict:
    """Columna de ui.table con fecha en format_date_global en el row, mostrada en format_date_global y ordenada por fecha real."""
    return {"name": name, "label": label, "field": field or name, "align": align, "sortable": sortable,
            ":format": _JS_FECHA, ":sort": _JS_SORT_FECHA}


def input_fecha(etiqueta: str, valor: Any = None, clearable: bool = False) -> ui.input:
    """Input de fecha en format_date_global con calendario. Leer el valor con fecha_api(inp.value)."""
    props = (f'{INPUT_PROPS} mask="{MASCARA_FECHA}" placeholder="{PLACEHOLDER_FECHA}"'
             + (" clearable" if clearable else ""))
    inp = ui.input(etiqueta, value=fecha_ui(valor)).props(props)
    with inp:
        with ui.menu().props("no-parent-event") as menu:
            ui.date(mask=format_date_global).bind_value(inp).props("first-day-of-week=1") \
                .on_value_change(menu.close)
    with inp.add_slot("append"):
        ui.icon("event").classes("cursor-pointer").on("click", lambda: menu.open() if inp.enabled else None)
    return inp


def vacio_a_none(v: Any) -> Any:
    if isinstance(v, str):
        v = v.strip()
        return v or None
    return v


def titulo_vista(titulo: str, subtitulo: str = "") -> None:
    ui.label(titulo).classes("text-h4 q-mb-xs text-weight-bold t-text")
    if subtitulo:
        ui.label(subtitulo).classes("t-muted q-mb-lg")


def tarjeta():
    return ui.card().classes("t-panel q-pa-lg w-full shadow-2")


def sin_seleccion(app_instance, texto: str, vista: str = "buscar") -> None:
    with tarjeta().classes("items-center text-center"):
        ui.icon("info", size="3rem").classes("text-warning")
        ui.label(texto).classes("text-h6 t-muted")
        ui.button("Ir al buscador", icon="search", on_click=lambda: app_instance.change_view(vista)) \
            .props("unelevated color=primary")


def slot_badge_estado(table, columna: str = "estado") -> None:
    """Badge de color para la columna de estado (usa row.estado_color y row.estado_txt)."""
    table.add_slot(f"body-cell-{columna}", """
        <q-td :props="props">
            <q-badge :color="props.row.estado_color">{{ props.row.estado_txt }}</q-badge>
        </q-td>
    """)


def slot_boton(table, columna: str, evento: str, icono: str = "edit", color: str = "primary",
               tooltip: str = "") -> None:
    tip = f"<q-tooltip>{tooltip}</q-tooltip>" if tooltip else ""
    table.add_slot(f"body-cell-{columna}", f"""
        <q-td :props="props">
            <q-btn flat dense round icon="{icono}" color="{color}"
                   @click="$parent.$emit('{evento}', props.row)">{tip}</q-btn>
        </q-td>
    """)


def tabla(columns: list, rows: list, paginacion: int = 15, row_key: str = "id"):
    return ui.table(columns=columns, rows=rows, row_key=row_key, pagination=paginacion) \
        .classes("w-full t-row").props("flat bordered separator=cell")


# =====================================================================
# FORMULARIOS DECLARATIVOS
# =====================================================================
# Cada campo: (clave, etiqueta, tipo, opciones)
#   tipo: 'text' | 'textarea' | 'number' | 'int' | 'date' | 'select' | 'switch' | 'readonly'
def construir_form(campos: list[tuple], valores: Optional[dict] = None, columnas: int = 3) -> dict:
    valores = valores or {}
    inputs: dict[str, Any] = {}
    largos = [c for c in campos if c[2] == "textarea"]
    with ui.grid(columns=columnas).classes("w-full q-gutter-md"):
        for clave, etiqueta, tipo, *extra in campos:
            if tipo == "textarea":
                continue
            v = valores.get(clave)
            if tipo == "select":
                opciones = extra[0] if extra else []
                defecto = extra[1] if len(extra) > 1 else None
                inp = ui.select(opciones, label=etiqueta, value=v if v is not None else defecto) \
                    .props(INPUT_PROPS)
            elif tipo == "switch":
                inp = ui.switch(etiqueta, value=True if v is None else bool(v))
            elif tipo in ("number", "int"):
                inp = ui.number(etiqueta, value=v if v is not None else (extra[0] if extra else None),
                                precision=0 if tipo == "int" else None).props(INPUT_PROPS)
            elif tipo == "date":
                inp = input_fecha(etiqueta, v)
            elif tipo == "readonly":
                inp = ui.input(etiqueta, value=s(v)).props(f"{INPUT_PROPS} readonly").classes("opacity-70")
            else:
                inp = ui.input(etiqueta, value=s(v) if v is not None else (extra[0] if extra else "")) \
                    .props(INPUT_PROPS)
            inputs[clave] = (inp, tipo)
    for clave, etiqueta, tipo, *_ in largos:
        inputs[clave] = (ui.textarea(etiqueta, value=s(valores.get(clave))).props(INPUT_PROPS).classes("w-full"),
                         tipo)
    return inputs


def leer_form(inputs: dict) -> dict:
    datos = {}
    for clave, (inp, tipo) in inputs.items():
        if tipo == "readonly":
            continue
        v = inp.value
        if tipo == "int":
            v = int(v) if v not in (None, "") else None
        elif tipo == "number":
            v = float(v) if v not in (None, "") else None
        elif tipo == "switch":
            v = bool(v)
        elif tipo == "date":
            v = fecha_api(v)
        else:
            v = vacio_a_none(v)
        datos[clave] = v
    return datos


def faltan_obligatorios(datos: dict, obligatorios: dict[str, str]) -> bool:
    """obligatorios = {clave: etiqueta}. Notifica y devuelve True si falta alguno."""
    faltan = [et for k, et in obligatorios.items() if datos.get(k) in (None, "")]
    if faltan:
        aviso(f"Campos obligatorios: {', '.join(faltan)}")
        return True
    return False
