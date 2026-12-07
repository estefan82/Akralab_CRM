# web/incidencias/views/editar.py
# Ficha de incidencia: datos del equipo e incidencia, observaciones y órdenes de trabajo (parte de asistencia).
from __future__ import annotations

from typing import Optional

from nicegui import ui

from web.zcommon import api
from web.zcommon.catalogos import opciones_tecnicos, todas
from web.zcommon.firma import PanelFirma
from web.zcommon.parte_pdf import generar_parte, publicar_pdf
from web.zcommon.comun import (
    INPUT_PROPS, aviso, construir_form, eur, faltan_obligatorios, fecha_ui, leer_form, num, ok, s, sin_seleccion,
    tarjeta, titulo_vista,
)

TE_TI = {"TE": "TE", "TI": "TI"}
FI_FE = {"FI": "FI", "FE": "FE"}
HORA_PROPS = 'mask="##:##" placeholder="hh:mm"'


def _campos_incidencia(cat: dict) -> list[tuple]:
    return [
        ("no_ot", "Nº OT (vacío = automático)", "text"),
        ("fecha_inicio", "Fecha inicio", "date"),
        ("fecha_fin", "Fecha fin", "date"),
        ("id_estado_incidencia", "Estado *", "select", cat["estados-incidencia"]),
        ("id_tipo_incidencia", "Tipo de incidencia", "select", cat["tipos-incidencia"]),
        ("id_taller", "Taller", "select", cat["talleres"]),
        ("id_tipo_equipo", "Tipo de equipo", "select", cat["tipos-equipo"]),
        ("id_marca", "Marca", "select", cat["marcas"]),
        ("modelo", "Modelo", "text"),
        ("no_serie", "Nº de serie", "text"),
        ("id_estado_equipo", "Estado del equipo", "select", cat["estados-equipo"]),
        ("equipo_sustitucion", "Equipo de sustitución", "text"),
        ("te_ti", "TE / TI", "select", TE_TI),
        ("fi_fe", "FI / FE", "select", FI_FE),
        ("hotline", "Hotline", "switch"),
        ("detalle", "Detalle", "textarea"),
    ]


def _campos_ot(tecnicos: dict) -> list[tuple]:
    return [
        ("id_tecnico", "Técnico", "select", tecnicos),
        ("fecha", "Fecha", "date"),
        ("hora_inicio", "Hora inicio", "text"),
        ("hora_fin", "Hora fin", "text"),
        ("horas_trabajo", "Horas de trabajo (auto)", "number", 0),
        ("tiempo_desplazamiento", "Tiempo desplazamiento", "text"),
        ("km_desplazamiento", "Km desplazamiento", "int", 0),
        ("firma_conforme", "Firma conforme (nombre)", "text"),
        ("descripcion_incidencia", "Descripción de la incidencia", "textarea"),
        ("descripcion_asistencia", "Descripción de la asistencia", "textarea"),
    ]


def _minutos(hhmm) -> Optional[int]:
    """'08:30' -> 510. Hora incompleta o no válida -> None."""
    texto = str(hhmm or "")
    if len(texto) != 5:          # La máscara hh:mm aún no está completa
        return None
    try:
        h, m = texto.split(":")
        h, m = int(h), int(m)
    except ValueError:
        return None
    return h * 60 + m if 0 <= h < 24 and 0 <= m < 60 else None


def _horas_entre(inicio, fin) -> Optional[float]:
    """Horas decimales entre inicio y fin (misma regla que la API). None si falta alguna o fin <= inicio."""
    a, b = _minutos(inicio), _minutos(fin)
    if a is None or b is None or b <= a:
        return None
    return round((b - a) / 60, 2)


def _limpiar_selects(inputs: dict) -> None:
    """Los desplegables opcionales se pueden vaciar."""
    for inp, tipo in inputs.values():
        if tipo == "select":
            inp.props("clearable")


async def formulario_incidencia(app_instance, incidencia_id: Optional[int], id_cliente: Optional[int] = None) -> None:
    inc: dict = {}
    if incidencia_id:
        inc = await api.try_get(f"/incidencias/{incidencia_id}")
        if not inc:
            sin_seleccion(app_instance, "No se pudo cargar la incidencia.")
            return
        titulo_vista(f"Incidencia {inc['no_ot']}",
                     f"Cliente {inc.get('no_cliente')} · {inc.get('cliente_nombre')}"
                     + (f" · Alta por {inc['username']}" if inc.get("username") else ""))
    else:
        titulo_vista("Nueva incidencia", "Datos del cliente, del equipo y de la incidencia.")
        inc = {"id_cliente": id_cliente}

    cat = await todas(inc)
    # Clientes activos (y el actual aunque esté desactivado) para el buscador del desplegable
    clientes = await api.try_get("/clientes", default=[], limit=5000)
    opciones_cli = {c["id"]: f"{c['no_cliente']} · {c['nombre']}" for c in clientes
                    if c["enable"] or c["id"] == inc.get("id_cliente")}

    with tarjeta().classes("q-gutter-y-md"):
        ui.label("1. Cliente").classes("text-subtitle1 text-weight-bold text-primary")
        with ui.grid(columns=2).classes("w-full q-gutter-md"):
            sel_cliente = ui.select(opciones_cli, label="Cliente *", value=inc.get("id_cliente"), with_input=True) \
                .props(f"{INPUT_PROPS} options-dense")
            sel_dir = ui.select({}, label="Dirección alternativa", value=None).props(f"{INPUT_PROPS} clearable")

        async def cargar_direcciones(id_cli: Optional[int], valor: Optional[int] = None) -> None:
            dirs = await api.try_get(f"/clientes/{id_cli}/direcciones", default=[]) if id_cli else []
            sel_dir.set_options({d["id"]: " · ".join(p for p in (d.get("nombre"), d["direccion"]) if p)
                                 for d in dirs}, value=valor)

        sel_cliente.on_value_change(lambda e: cargar_direcciones(e.value))
        await cargar_direcciones(inc.get("id_cliente"), inc.get("id_direccion"))

        ui.separator()
        ui.label("2. Equipo e incidencia").classes("text-subtitle1 text-weight-bold text-primary")
        inputs = construir_form(_campos_incidencia(cat), inc, columnas=3)
        _limpiar_selects(inputs)
        inputs["id_estado_incidencia"][0].props(remove="clearable")
        if not incidencia_id:
            inputs["hotline"][0].value = False
            if cat["estados-incidencia"]:
                inputs["id_estado_incidencia"][0].value = next(iter(cat["estados-incidencia"]))

        async def guardar() -> None:
            datos = leer_form(inputs)
            datos["id_cliente"] = sel_cliente.value
            datos["id_direccion"] = sel_dir.value
            if faltan_obligatorios(datos, {"id_cliente": "Cliente", "id_estado_incidencia": "Estado"}):
                return
            for clave in ("no_ot", "fecha_inicio"):   # NOT NULL: vacío = automático / no tocar
                if datos.get(clave) is None:
                    datos.pop(clave)
            if incidencia_id:
                res = await api.try_request("PUT", f"/incidencias/{incidencia_id}", json=datos)
            else:
                res = await api.try_request("POST", "/incidencias", json=datos)
            if res:
                ok(f"Incidencia {res['no_ot']} guardada")
                app_instance.change_view("editar", selected_incidencia_id=res["id"])

        with ui.row().classes("w-full justify-end q-mt-md q-gutter-x-md"):
            ui.button("Volver", icon="arrow_back", on_click=lambda: app_instance.change_view("buscar")).props("flat")
            ui.button("Guardar incidencia", icon="save", on_click=guardar).props("unelevated color=primary")

    if incidencia_id:
        with ui.tabs().classes("w-full q-mt-md") as tabs:
            tab_ot = ui.tab("ordenes", "Órdenes de trabajo", icon="engineering")
            tab_obs = ui.tab("obs", f"Observaciones ({len(inc.get('observaciones', []))})", icon="comment")
        with ui.tab_panels(tabs, value=tab_ot).classes("w-full bg-transparent"):
            with ui.tab_panel(tab_ot).classes("q-pa-none"):
                await _panel_ordenes(incidencia_id, inc)
            with ui.tab_panel(tab_obs).classes("q-pa-none"):
                await _panel_observaciones(incidencia_id, tab_obs)


# =====================================================================
# OBSERVACIONES
# =====================================================================
async def _panel_observaciones(incidencia_id: int, tab) -> None:
    with tarjeta().classes("q-gutter-y-md"):
        with ui.row().classes("w-full items-end no-wrap gap-2"):
            nueva = ui.textarea("Nueva observación").props(f"{INPUT_PROPS} autogrow").classes("col")
            ui.button("Añadir", icon="add_comment", on_click=lambda: agregar()).props("unelevated color=primary")
        lista = ui.column().classes("w-full q-gutter-y-sm")

    async def pintar() -> None:
        inc = await api.try_get(f"/incidencias/{incidencia_id}", default={})
        obs = inc.get("observaciones", [])
        tab.props(f'label="Observaciones ({len(obs)})"')
        lista.clear()
        with lista:
            if not obs:
                ui.label("Sin observaciones.").classes("t-faint text-italic")
            for o in obs:
                with ui.row().classes("w-full items-start justify-between no-wrap t-row q-pa-sm rounded-borders"):
                    with ui.column().classes("gap-1"):
                        ui.label(f"{fecha_ui(o.get('fecha'))} · {o.get('username') or '—'}") \
                            .classes("text-caption t-muted")
                        ui.label(o["texto"]).classes("t-text").style("white-space: pre-wrap")
                    ui.button(icon="delete", on_click=lambda o=o: borrar(o)) \
                        .props('flat dense color=red aria-label="Borrar observación"')

    async def agregar() -> None:
        texto = (nueva.value or "").strip()
        if not texto:
            aviso("Escribe la observación.")
            return
        if await api.try_request("POST", f"/incidencias/{incidencia_id}/observaciones", json={"texto": texto}):
            nueva.value = ""
            await pintar()

    async def borrar(o: dict) -> None:
        if await api.try_request("DELETE", f"/incidencias/observaciones/{o['id']}") is not None:
            ok("Observación eliminada")
            await pintar()

    await pintar()


# =====================================================================
# ÓRDENES DE TRABAJO
# =====================================================================
async def _panel_ordenes(incidencia_id: int, inc: dict) -> None:
    with tarjeta():
        with ui.row().classes("w-full justify-end q-mb-sm"):
            ui.button("Nueva orden de trabajo", icon="add", on_click=lambda: abrir(None)) \
                .props("unelevated color=secondary size=sm")
        lista = ui.column().classes("w-full q-gutter-y-sm")

    # ---------- Diálogo de alta / edición ----------
    with ui.dialog().props("persistent") as dlg, \
            ui.card().classes("t-panel q-pa-lg").style("min-width: min(900px, 96vw)"):
        titulo = ui.label("").classes("text-h6")
        cont_form = ui.column().classes("w-full")
        ui.label("Artículos / material").classes("text-subtitle2 text-weight-bold text-primary q-mt-md")
        cont_lineas = ui.column().classes("w-full q-gutter-y-xs")
        with ui.row().classes("w-full items-center justify-between"):
            ui.button("Añadir artículo", icon="add",
                      on_click=lambda: (ctx["lineas"].append({"articulo": "", "cantidad": 1, "precio": 0}),
                                        pintar_lineas())) \
                .props("outline color=primary size=sm")
            lbl_total = ui.label("").classes("text-subtitle1 text-weight-bold t-text")
        ui.separator().classes("q-my-md")
        firma = PanelFirma("Firma del cliente")
        ctx: dict = {"lineas": []}
        etiquetas_total: list = []     # Label del total de cada línea (mismo índice que ctx["lineas"])

        def _importe(l: dict) -> float:
            return float(l.get("cantidad") or 0) * float(l.get("precio") or 0)

        def actualizar_totales() -> None:
            for l, lbl in zip(ctx["lineas"], etiquetas_total):
                lbl.text = eur(_importe(l))
            lbl_total.text = f"Total: {eur(sum(_importe(l) for l in ctx['lineas']))}"

        def pintar_lineas() -> None:
            cont_lineas.clear()
            etiquetas_total.clear()
            with cont_lineas:
                if not ctx["lineas"]:
                    ui.label("Sin artículos.").classes("t-faint text-italic")
                for i, l in enumerate(ctx["lineas"]):
                    with ui.row().classes("w-full items-center no-wrap gap-2"):
                        ui.input("Artículo", value=s(l.get("articulo"))).props(INPUT_PROPS).classes("col") \
                            .bind_value(l, "articulo")
                        ui.number("Precio €", value=l.get("precio", 0), min=0, step=0.01, format="%.2f") \
                            .props(INPUT_PROPS).classes("w-28").bind_value(l, "precio") \
                            .on_value_change(actualizar_totales)
                        ui.number("Cant.", value=l.get("cantidad", 1), min=0) \
                            .props(INPUT_PROPS).classes("w-20").bind_value(l, "cantidad") \
                            .on_value_change(actualizar_totales)
                        etiquetas_total.append(ui.label("").classes("w-28 text-right text-weight-medium t-text"))
                        ui.button(icon="delete", on_click=lambda i=i: (ctx["lineas"].pop(i), pintar_lineas())) \
                            .props('flat dense color=red aria-label="Quitar artículo"')
            actualizar_totales()

        async def guardar() -> None:
            datos = leer_form(ctx["inputs"])
            for clave in ("hora_inicio", "hora_fin", "tiempo_desplazamiento"):
                v = datos.get(clave)
                if v and len(v) != 5:
                    aviso(f"Hora no válida en '{clave.replace('_', ' ')}': usa hh:mm.")
                    return
            if datos.get("hora_inicio") and datos.get("hora_fin") \
                    and _horas_entre(datos["hora_inicio"], datos["hora_fin"]) is None:
                aviso("La hora de fin debe ser posterior a la hora de inicio.")
                return
            datos["horas_trabajo"] = datos.get("horas_trabajo") or 0
            datos["km_desplazamiento"] = datos.get("km_desplazamiento") or 0
            if datos.get("fecha") is None:
                datos.pop("fecha")
            datos["lineas"] = [{"articulo": l["articulo"].strip(), "cantidad": l.get("cantidad") or 1,
                                "precio": l.get("precio") or 0, "orden": i + 1}
                               for i, l in enumerate(ctx["lineas"]) if (l.get("articulo") or "").strip()]
            try:
                datos["firma_cliente"] = await firma.valor()
            except TimeoutError:
                aviso("No se pudo leer la firma del cliente. Inténtalo de nuevo.")
                return
            if ctx.get("id"):
                res = await api.try_request("PUT", f"/incidencias/ordenes/{ctx['id']}", json=datos)
            else:
                res = await api.try_request("POST", f"/incidencias/{incidencia_id}/ordenes", json=datos)
            if res:
                dlg.close()
                ok("Orden de trabajo guardada")
                await pintar()

        with ui.row().classes("w-full justify-end q-gutter-sm q-mt-md"):
            ui.button("Cancelar", on_click=dlg.close).props("flat")
            ui.button("Guardar", icon="save", on_click=guardar).props("unelevated color=primary")

    async def abrir(ot: Optional[dict]) -> None:
        tecnicos = await opciones_tecnicos(ot.get("id_tecnico") if ot else None)
        valores = dict(ot) if ot else {"descripcion_incidencia": inc.get("detalle")}
        ctx["id"] = ot["id"] if ot else None
        ctx["lineas"] = [{"articulo": l["articulo"], "cantidad": l["cantidad"], "precio": l.get("precio") or 0}
                         for l in (ot or {}).get("lineas", [])]
        titulo.text = f"Orden de trabajo #{ot['id']}" if ot else "Nueva orden de trabajo"
        cont_form.clear()
        with cont_form:
            ctx["inputs"] = construir_form(_campos_ot(tecnicos), valores, columnas=4)
        _limpiar_selects(ctx["inputs"])
        for clave in ("hora_inicio", "hora_fin", "tiempo_desplazamiento"):
            ctx["inputs"][clave][0].props(HORA_PROPS)
        ini, fin, horas = (ctx["inputs"][c][0] for c in ("hora_inicio", "hora_fin", "horas_trabajo"))
        horas.props('hint="Se calcula con hora inicio y hora fin"')

        def calcular_horas() -> None:
            # Con inicio y fin completos el campo es automático y de solo lectura
            h = _horas_entre(ini.value, fin.value)
            if h is None:
                horas.props(remove="readonly")
            else:
                horas.props("readonly")
                horas.value = h

        ini.on_value_change(calcular_horas)
        fin.on_value_change(calcular_horas)
        calcular_horas()
        pintar_lineas()
        dlg.open()
        firma.iniciar((ot or {}).get("firma_cliente"))

    async def imprimir(ot: dict) -> None:
        """Genera el parte de asistencia con los datos guardados (los recarga por si han cambiado)."""
        datos_inc = await api.try_get(f"/incidencias/{incidencia_id}")
        if not datos_inc:
            return
        cliente = await api.try_get(f"/clientes/{datos_inc['id_cliente']}", default={})
        direccion = next((d for d in cliente.get("direcciones", []) if d["id"] == datos_inc.get("id_direccion")), None)
        pdf = generar_parte(datos_inc, ot, cliente, direccion)
        nombre = f"Parte_{datos_inc['no_ot']}_{(ot.get('fecha') or '').replace('/', '-')}.pdf"
        ui.navigate.to(publicar_pdf(pdf, nombre), new_tab=True)

    async def borrar(ot: dict) -> None:
        if await api.try_request("DELETE", f"/incidencias/ordenes/{ot['id']}") is not None:
            ok("Orden de trabajo eliminada")
            await pintar()

    async def pintar() -> None:
        ordenes = await api.try_get(f"/incidencias/{incidencia_id}/ordenes", default=[])
        lista.clear()
        with lista:
            if not ordenes:
                ui.label("Sin órdenes de trabajo.").classes("t-faint text-italic")
            for ot in ordenes:
                with ui.card().classes("t-row w-full q-pa-md shadow-0"):
                    with ui.row().classes("w-full items-center justify-between no-wrap"):
                        with ui.column().classes("gap-0"):
                            horario = " – ".join(h for h in (ot.get("hora_inicio"), ot.get("hora_fin")) if h)
                            ui.label(f"{fecha_ui(ot.get('fecha'))}  {horario}").classes("text-weight-bold t-text")
                            ui.label(f"{ot.get('tecnico_nombre') or 'Sin técnico'} · "
                                     f"{num(ot.get('horas_trabajo'))} h · {ot.get('km_desplazamiento') or 0} km") \
                                .classes("text-caption t-muted")
                        with ui.row().classes("q-gutter-xs no-wrap"):
                            ui.button("Parte PDF", icon="picture_as_pdf", on_click=lambda ot=ot: imprimir(ot)) \
                                .props("flat dense no-caps color=primary")
                            ui.button(icon="edit", on_click=lambda ot=ot: abrir(ot)) \
                                .props('flat dense color=primary aria-label="Editar orden"')
                            ui.button(icon="delete", on_click=lambda ot=ot: borrar(ot)) \
                                .props('flat dense color=red aria-label="Borrar orden"')
                    if ot.get("descripcion_asistencia"):
                        ui.label(ot["descripcion_asistencia"]).classes("t-text q-mt-sm").style("white-space: pre-wrap")
                    if ot.get("lineas"):
                        total = sum(float(l.get("total") or 0) for l in ot["lineas"])
                        ui.label(" · ".join(f"{num(l['cantidad'], 0)} × {l['articulo']}" for l in ot["lineas"])
                                 + (f"  —  Total {eur(total)}" if total else "")) \
                            .classes("text-caption t-muted q-mt-xs")
                    if ot.get("firma_cliente"):
                        ui.label("Firmada por el cliente").classes("text-caption text-positive q-mt-xs")

    await pintar()


async def render(app_instance):
    incidencia_id = app_instance.state.get("selected_incidencia_id")
    if not incidencia_id:
        titulo_vista("Ficha de incidencia")
        sin_seleccion(app_instance, "No hay ninguna incidencia seleccionada.")
        return
    await formulario_incidencia(app_instance, incidencia_id)
