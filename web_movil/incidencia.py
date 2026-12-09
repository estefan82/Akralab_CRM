# web_movil/incidencia.py
# Resumen de la incidencia con sus partes (órdenes de trabajo) y formulario del parte con la firma del cliente.
from __future__ import annotations

from datetime import datetime
from typing import Optional

from nicegui import app, ui

from web.zcommon import api
from web.zcommon.catalogos import opciones_tecnicos
from web.zcommon.comun import num
from web.zcommon.firma import PanelFirma
from web.zcommon.parte_pdf import TEXTO_ACEPTACION, generar_parte, publicar_pdf
from web_movil.comun import cabecera, contenedor, fecha_iso, hoy_iso, requiere_sesion


def _dato(etiqueta: str, valor) -> None:
    if valor in (None, ""):
        return
    with ui.column().classes("gap-0"):
        ui.label(etiqueta).classes("m-etq")
        ui.label(str(valor)).style("white-space: pre-wrap")


async def _abrir_pdf(inc: dict, ot: dict) -> None:
    cliente = await api.try_get(f"/clientes/{inc['id_cliente']}", default={})
    direccion = next((d for d in cliente.get("direcciones", []) if d["id"] == inc.get("id_direccion")), None)
    pdf = generar_parte(inc, ot, cliente, direccion)
    nombre = f"Parte_{inc['no_ot']}_{(ot.get('fecha') or '').replace('/', '-')}.pdf"
    ui.navigate.to(publicar_pdf(pdf, nombre), new_tab=True)


# =====================================================================
# RESUMEN DE LA INCIDENCIA
# =====================================================================
@ui.page("/incidencia/{id_incidencia}")
async def pagina_incidencia(id_incidencia: int):
    if not requiere_sesion():
        return
    inc = await api.try_get(f"/incidencias/{id_incidencia}")
    cabecera(f"OT {inc['no_ot']}" if inc else "Incidencia", volver="/pendientes")
    if not inc:
        with contenedor():
            ui.label("No se ha encontrado la incidencia.").classes("t-faint")
        return
    ordenes = await api.try_get(f"/incidencias/{id_incidencia}/ordenes", default=[])

    with contenedor():
        with ui.card().classes("t-panel m-tarjeta w-full gap-3"):
            with ui.row().classes("items-center gap-2"):
                ui.badge(inc.get("estado_nombre") or "—", color="primary").classes("text-body2 q-px-sm")
                if inc.get("hotline"):
                    ui.badge("Hotline", color="deep-orange").classes("text-body2 q-px-sm")
            _dato("Cliente", inc.get("cliente_nombre"))
            equipo = " ".join(p for p in (inc.get("tipo_equipo_nombre"), inc.get("marca_nombre"),
                                          inc.get("modelo")) if p)
            _dato("Equipo", equipo)
            _dato("Nº de serie", inc.get("no_serie"))
            _dato("Fecha de inicio", inc.get("fecha_inicio"))
            _dato("Detalle", inc.get("detalle"))

        ui.button("Nuevo parte para firmar", icon="draw",
                  on_click=lambda: ui.navigate.to(f"/incidencia/{id_incidencia}/parte/nuevo")) \
            .props("unelevated color=primary").classes("m-btn w-full")

        ui.label(f"Partes de trabajo ({len(ordenes)})").classes("text-subtitle1 text-weight-bold q-mt-sm") \
            .props('role="heading" aria-level="2"')
        if not ordenes:
            ui.label("Todavía no hay partes en esta incidencia.").classes("t-faint text-italic")
        for ot in ordenes:
            firmado = bool(ot.get("firma_cliente"))
            with ui.card().classes("t-panel m-tarjeta w-full gap-2"):
                with ui.row().classes("w-full items-center justify-between no-wrap"):
                    with ui.column().classes("gap-0"):
                        horario = " – ".join(h for h in (ot.get("hora_inicio"), ot.get("hora_fin")) if h)
                        ui.label(f"{ot.get('fecha') or ''}  {horario}").classes("text-weight-bold")
                        ui.label(f"{ot.get('tecnico_nombre') or 'Sin técnico'} · {num(ot.get('horas_trabajo'))} h") \
                            .classes("t-muted text-body2")
                    ui.badge("Firmado" if firmado else "Sin firmar",
                             color="positive" if firmado else "orange").classes("text-body2 q-px-sm")
                with ui.row().classes("w-full no-wrap gap-2"):
                    ui.button("Ver / firmar" if not firmado else "Abrir", icon="edit",
                              on_click=lambda ot=ot: ui.navigate.to(f"/incidencia/{id_incidencia}/parte/{ot['id']}")) \
                        .props("outline color=primary no-caps").classes("m-btn col")
                    ui.button("PDF", icon="picture_as_pdf", on_click=lambda ot=ot: _abrir_pdf(inc, ot)) \
                        .props("outline color=primary no-caps").classes("m-btn col")


# =====================================================================
# PARTE DE TRABAJO + FIRMA
# =====================================================================
def _minutos(hhmm: Optional[str]) -> Optional[int]:
    try:
        h, m = (int(x) for x in str(hhmm or "").split(":")[:2])
    except ValueError:
        return None
    return h * 60 + m if 0 <= h < 24 and 0 <= m < 60 else None


@ui.page("/incidencia/{id_incidencia}/parte/{id_ot}")
async def pagina_parte(id_incidencia: int, id_ot: str):
    if not requiere_sesion():
        return
    volver = f"/incidencia/{id_incidencia}"
    inc = await api.try_get(f"/incidencias/{id_incidencia}")
    ot: dict = {}
    if inc and id_ot != "nuevo":
        ordenes = await api.try_get(f"/incidencias/{id_incidencia}/ordenes", default=[])
        ot = next((o for o in ordenes if str(o["id"]) == id_ot), {})
    cabecera(("Parte" if ot else "Nuevo parte") + (f" · {inc['no_ot']}" if inc else ""), volver=volver)
    if not inc or (id_ot != "nuevo" and not ot):
        with contenedor():
            ui.label("No se ha encontrado el parte.").classes("t-faint")
        return

    # El último técnico elegido en este móvil se propone por defecto en los partes nuevos
    id_tecnico = ot.get("id_tecnico") if ot else app.storage.user.get("ultimo_tecnico")
    tecnicos = await opciones_tecnicos(id_tecnico)
    if id_tecnico not in tecnicos:
        id_tecnico = None
    lineas: list[dict] = [{"articulo": l["articulo"], "cantidad": l["cantidad"], "precio": l.get("precio") or 0}
                          for l in ot.get("lineas", [])]

    with contenedor():
        ui.label(inc.get("cliente_nombre") or "").classes("text-subtitle1 text-weight-bold")

        # ---------- Datos del trabajo ----------
        with ui.card().classes("t-panel m-tarjeta w-full gap-3"):
            ui.label("Datos del trabajo").classes("text-subtitle1 text-weight-bold") \
                .props('role="heading" aria-level="2"')
            sel_tecnico = ui.select(tecnicos, label="Técnico", value=id_tecnico).props("outlined") \
                .classes("w-full")
            inp_fecha = ui.input("Fecha", value=fecha_iso(ot.get("fecha")) or hoy_iso()) \
                .props("outlined type=date stack-label").classes("w-full")
            with ui.row().classes("w-full no-wrap gap-2 items-start"):
                inp_ini = ui.input("Hora inicio", value=ot.get("hora_inicio") or "") \
                    .props("outlined type=time stack-label").classes("col")
                inp_fin = ui.input("Hora fin", value=ot.get("hora_fin") or "") \
                    .props("outlined type=time stack-label").classes("col")
            with ui.row().classes("w-full no-wrap gap-2"):
                ui.button("Inicio = ahora", icon="schedule",
                          on_click=lambda: inp_ini.set_value(datetime.now().strftime("%H:%M"))) \
                    .props("flat no-caps color=primary").classes("col")
                ui.button("Fin = ahora", icon="schedule",
                          on_click=lambda: inp_fin.set_value(datetime.now().strftime("%H:%M"))) \
                    .props("flat no-caps color=primary").classes("col")
            lbl_horas = ui.label("").classes("t-muted").props('aria-live="polite"')
            with ui.row().classes("w-full no-wrap gap-2 items-start"):
                inp_despl = ui.input("Desplazamiento (hh:mm)", value=ot.get("tiempo_desplazamiento") or "") \
                    .props('outlined mask="##:##" inputmode=numeric').classes("col")
                inp_km = ui.number("Km", value=ot.get("km_desplazamiento") or 0, min=0, precision=0) \
                    .props("outlined inputmode=numeric").classes("col")
            txt_incidencia = ui.textarea("Avería / motivo de la visita",
                                         value=ot.get("descripcion_incidencia") if ot else inc.get("detalle")) \
                .props("outlined autogrow").classes("w-full")
            txt_asistencia = ui.textarea("Trabajo realizado", value=ot.get("descripcion_asistencia") or "") \
                .props("outlined autogrow").classes("w-full")

        def calcular_horas() -> None:
            a, b = _minutos(inp_ini.value), _minutos(inp_fin.value)
            if a is None or b is None:
                lbl_horas.text = ""
            elif b <= a:
                lbl_horas.text = "La hora de fin debe ser posterior al inicio."
            else:
                lbl_horas.text = f"Tiempo de trabajo: {num((b - a) / 60)} h"

        inp_ini.on_value_change(calcular_horas)
        inp_fin.on_value_change(calcular_horas)
        calcular_horas()

        # ---------- Material ----------
        with ui.card().classes("t-panel m-tarjeta w-full gap-2"):
            ui.label("Material utilizado").classes("text-subtitle1 text-weight-bold") \
                .props('role="heading" aria-level="2"')
            cont_lineas = ui.column().classes("w-full gap-2")
            ui.button("Añadir material", icon="add",
                      on_click=lambda: (lineas.append({"articulo": "", "cantidad": 1, "precio": 0}),
                                        pintar_lineas())) \
                .props("outline color=primary no-caps").classes("m-btn w-full")

        def pintar_lineas() -> None:
            cont_lineas.clear()
            with cont_lineas:
                if not lineas:
                    ui.label("Sin material.").classes("t-faint text-italic")
                for i, l in enumerate(lineas):
                    with ui.row().classes("w-full no-wrap items-start gap-2"):
                        ui.input("Artículo").props("outlined").classes("col").bind_value(l, "articulo")
                        ui.number("Cant.", min=0).props("outlined inputmode=decimal").style("width: 90px") \
                            .bind_value(l, "cantidad")
                        ui.button(icon="delete", on_click=lambda i=i: (lineas.pop(i), pintar_lineas())) \
                            .props(f'flat round color=red size=lg aria-label="Quitar material {i + 1}"')

        pintar_lineas()

        # ---------- Conformidad y firma del cliente ----------
        with ui.card().classes("t-panel m-tarjeta w-full gap-3"):
            ui.label("Conformidad del cliente").classes("text-subtitle1 text-weight-bold") \
                .props('role="heading" aria-level="2"')
            inp_nombre = ui.input("Nombre de quien firma", value=ot.get("firma_conforme") or "") \
                .props("outlined autocomplete=off autocapitalize=words").classes("w-full")
            firma = PanelFirma("Firma del cliente", alto=230)
            ui.label(TEXTO_ACEPTACION + " Con su firma acepta además el tratamiento de sus datos según el RGPD "
                     "(texto completo en el parte).").classes("t-muted text-caption")

    async def guardar(exigir_firma: bool) -> None:
        for etiqueta, v in (("hora inicio", inp_ini.value), ("hora fin", inp_fin.value),
                            ("desplazamiento", inp_despl.value)):
            if v and _minutos(v) is None:
                ui.notify(f"Hora no válida en {etiqueta}: usa hh:mm.", type="warning", position="top")
                return
        a, b = _minutos(inp_ini.value), _minutos(inp_fin.value)
        if a is not None and b is not None and b <= a:
            ui.notify("La hora de fin debe ser posterior a la hora de inicio.", type="warning", position="top")
            return
        try:
            data_firma = await firma.valor()
        except TimeoutError:
            ui.notify("No se pudo leer la firma. Inténtalo de nuevo.", type="warning", position="top")
            return
        nombre = (inp_nombre.value or "").strip()
        if exigir_firma and (not data_firma or not nombre):
            ui.notify("Falta el nombre y la firma del cliente.", type="warning", position="top")
            return

        datos = {
            "id_tecnico": sel_tecnico.value,
            "fecha": inp_fecha.value or None,
            "hora_inicio": inp_ini.value or None,
            "hora_fin": inp_fin.value or None,
            "tiempo_desplazamiento": inp_despl.value or None,
            "km_desplazamiento": int(inp_km.value or 0),
            "descripcion_incidencia": (txt_incidencia.value or "").strip() or None,
            "descripcion_asistencia": (txt_asistencia.value or "").strip() or None,
            "firma_conforme": nombre or None,
            "firma_cliente": data_firma,
            "lineas": [{"articulo": l["articulo"].strip(), "cantidad": l.get("cantidad") or 1,
                        "precio": l.get("precio") or 0, "orden": i + 1}
                       for i, l in enumerate(lineas) if (l.get("articulo") or "").strip()],
        }
        if not ot:
            datos["horas_trabajo"] = 0
            if datos["fecha"] is None:
                datos.pop("fecha")
        for b_ in botones:
            b_.props("loading")
        try:
            if ot:
                res = await api.try_request("PUT", f"/incidencias/ordenes/{ot['id']}", json=datos)
            else:
                res = await api.try_request("POST", f"/incidencias/{id_incidencia}/ordenes", json=datos)
        finally:
            for b_ in botones:
                b_.props(remove="loading")
        if not res:
            return
        if sel_tecnico.value:
            app.storage.user["ultimo_tecnico"] = sel_tecnico.value
        ui.notify("Parte firmado y guardado" if data_firma else "Parte guardado (sin firma)",
                  type="positive", position="top")
        ui.navigate.to(volver)

    # Barra fija inferior: las acciones siempre a mano del pulgar
    with ui.element("div").classes("m-pie"):
        with ui.row().classes("w-full no-wrap gap-2"):
            botones = [
                ui.button("Guardar", icon="save", on_click=lambda: guardar(False))
                .props("outline color=primary no-caps").classes("m-btn col-4"),
                ui.button("Firmar y guardar", icon="draw", on_click=lambda: guardar(True))
                .props("unelevated color=positive no-caps").classes("m-btn col"),
            ]

    # La firma se pinta con JS: se espera a que el navegador esté conectado
    await ui.context.client.connected()
    # Repinta la firma al girar el móvil para que el trazo no quede desplazado
    ui.run_javascript(f"""
        window.addEventListener('resize', () => {{
          clearTimeout(window._akrGiro);
          window._akrGiro = setTimeout(() => akrFirma.init({firma.canvas.id}, akrFirma.valor({firma.canvas.id})), 250);
        }});""")
    firma.iniciar(ot.get("firma_cliente"))
