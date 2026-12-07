# web/zcommon/parte_pdf.py
# Parte de asistencia técnica en PDF (ReportLab). Replica el informe "Parte_Asistencia" de Access:
# cabecera con logo, datos de la OT y del cliente, equipo, descripciones, repuestos, mano de obra,
# firmas del técnico y del cliente y la cláusula RGPD al pie.
from __future__ import annotations

import base64
import io
import os
import secrets
from collections import OrderedDict
from pathlib import Path
from typing import Optional
from urllib.parse import quote

from fastapi import HTTPException
from fastapi.responses import Response
from nicegui import app
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from web.zcommon.comun import fecha_ui

LOGO = Path(__file__).resolve().parent.parent / "assets" / "logo_akralab.png"
EMPRESA = os.getenv("COMPANY_NAME", "AKRALAB, S.L.")
URL_PRIVACIDAD = os.getenv("COMPANY_PRIVACY_URL", "https://www.akralab.es/politica-privacidad-cookies/")

# Códigos de mano de obra fijos del parte de Access
COD_HORA_TRABAJO = "010278HTIAKR"
COD_HORA_DESPLAZAMIENTO = "010278HDPAKR"
COD_KM = "010278KMDESP"

TEXTO_RGPD = (
    "*En cumplimiento con la normativa RGPD, con su firma acepta el tratamiento de sus datos personales en los "
    "términos y condiciones indicadas a continuación. Responsable del tratamiento: {empresa}; Finalidades: gestionar "
    "y mantener los contactos y relaciones que se produzcan como consecuencia de la relación que mantiene con "
    "{empresa}, el mantenimiento de la relación mercantil y el envío de comunicaciones comerciales; Legitimación: "
    "su consentimiento, así como la ejecución de un contrato, procediendo éstos del propio interesado titular de "
    "los datos. Destinatarios: sus datos no serán cedidos a ninguna empresa, salvo obligación legal. Derechos: "
    "puede acceder, rectificar y suprimir los datos, así como otros derechos, como se explica en la información "
    "adicional. Información adicional: puede consultar la información adicional y detallada sobre protección de "
    "datos en nuestra página web {url}"
)
TEXTO_ACEPTACION = ("La aceptación del material detallado presume total conformidad por el Cliente con las "
                    "obligaciones y condiciones establecidas en el contrato de ventas referenciado.")

# Paleta sobria para impresión
_LINEA = colors.HexColor("#9aa5b1")
_FONDO = colors.HexColor("#f1f4f7")
_TEXTO = colors.HexColor("#1f2933")
_SUAVE = colors.HexColor("#52606d")

_N = ParagraphStyle("n", fontName="Helvetica", fontSize=9, leading=11.5, textColor=_TEXTO)
_B = ParagraphStyle("b", parent=_N, fontName="Helvetica-Bold")
_ETQ = ParagraphStyle("etq", parent=_N, fontName="Helvetica-Bold", fontSize=7.5, leading=9, textColor=_SUAVE)
_C = ParagraphStyle("c", parent=_N, alignment=1)
_R = ParagraphStyle("r", parent=_N, alignment=2)
_BR = ParagraphStyle("br", parent=_B, alignment=2)
_TIT = ParagraphStyle("tit", parent=_N, fontName="Helvetica-Bold", fontSize=13, leading=16, alignment=2)
_PEQ = ParagraphStyle("peq", parent=_N, fontSize=7, leading=8.5, textColor=_SUAVE)
_RGPD = ParagraphStyle("rgpd", parent=_N, fontSize=5.8, leading=7, textColor=_SUAVE)

ANCHO = A4[0] - 24 * mm   # Ancho útil con márgenes de 12 mm


def _e(v) -> str:
    """Escapa texto para Paragraph y conserva los saltos de línea."""
    s = "" if v is None else str(v)
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")


def _p(v, estilo=_N) -> Paragraph:
    return Paragraph(_e(v), estilo)


def _campo(etiqueta: str, valor, estilo=_N) -> list:
    """Etiqueta pequeña encima del valor (como los cuadros de Access)."""
    return [Paragraph(etiqueta.upper(), _ETQ), Paragraph(_e(valor) or "&nbsp;", estilo)]


def _horas(v) -> str:
    """Horas decimales -> H:MM (en Access el campo se mostraba como hora corta)."""
    try:
        total = round(float(v or 0) * 60)
    except (TypeError, ValueError):
        return ""
    return f"{total // 60}:{total % 60:02d}" if total else ""


def _hhmm_a_horas(v) -> str:
    """'00:45' -> '0:45' (mismo formato que las horas de trabajo)."""
    try:
        h, m = str(v).split(":")[:2]
        return _horas(int(h) + int(m) / 60)
    except (TypeError, ValueError):
        return ""


def _num(v) -> str:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return ""
    return f"{f:g}".replace(".", ",")


def _eur(v) -> str:
    try:
        return f"{float(v or 0):,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError):
        return ""


def _imagen_firma(data_url: Optional[str], ancho_max: float, alto_max: float) -> Optional[Image]:
    """Data URL PNG de la firma -> Image escalada sin deformar, o None si no hay firma válida."""
    if not data_url or not data_url.startswith("data:image/png;base64,"):
        return None
    try:
        crudo = base64.b64decode(data_url.split(",", 1)[1], validate=True)
        ancho_px, alto_px = ImageReader(io.BytesIO(crudo)).getSize()
    except Exception:          # Firma corrupta: el parte se genera igualmente sin ella
        return None
    escala = min(ancho_max / ancho_px, alto_max / alto_px)
    img = Image(io.BytesIO(crudo), width=ancho_px * escala, height=alto_px * escala)
    img.hAlign = "LEFT"
    return img


def _alto(p, ancho: float, minimo: float) -> float:
    """Alto de fila para un párrafo (o lista de flowables), con un mínimo (espacio para escribir o firmar a mano)."""
    h = sum(f.wrap(ancho - 10, 1000 * mm)[1] for f in (p if isinstance(p, list) else [p]))  # 10 = padding lateral
    return max(minimo, h + 6)                  # 6 = padding superior + inferior de _caja


def _caja(filas: list, anchos: list, estilo_extra: Optional[list] = None, fondo_cabecera: bool = False,
          altos: Optional[list] = None) -> Table:
    t = Table(filas, colWidths=anchos, rowHeights=altos)
    estilo = [
        ("BOX", (0, 0), (-1, -1), 0.8, _LINEA),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    if fondo_cabecera:
        estilo += [("BACKGROUND", (0, 0), (-1, 0), _FONDO), ("LINEBELOW", (0, 0), (-1, 0), 0.6, _LINEA)]
    t.setStyle(TableStyle(estilo + (estilo_extra or [])))
    return t


def _pie(canvas, doc) -> None:
    """Cláusula RGPD y nº de OT al pie de cada página."""
    canvas.saveState()
    p = Paragraph(TEXTO_RGPD.format(empresa=_e(EMPRESA), url=_e(URL_PRIVACIDAD)), _RGPD)
    _, alto = p.wrap(ANCHO, 30 * mm)
    p.drawOn(canvas, 12 * mm, 7 * mm)
    canvas.setStrokeColor(_LINEA)
    canvas.setLineWidth(0.5)
    canvas.line(12 * mm, 7 * mm + alto + 2, A4[0] - 12 * mm, 7 * mm + alto + 2)
    canvas.restoreState()


def generar_parte(inc: dict, ot: dict, cliente: dict, direccion: Optional[dict] = None) -> bytes:
    """Devuelve el PDF del parte de asistencia como bytes.
    inc / ot / cliente / direccion son los JSON tal cual los devuelve la API."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=12 * mm, rightMargin=12 * mm,
                            topMargin=10 * mm, bottomMargin=30 * mm,
                            title=f"Parte de asistencia {inc.get('no_ot', '')}", author=EMPRESA)
    story: list = []

    # ---------- Cabecera: logo + título ----------
    logo = Image(str(LOGO), width=54 * mm, height=54 * mm * 62 / 216) if LOGO.exists() else _p(EMPRESA, _B)
    cab = Table([[logo, Paragraph(f"PARTE DE ASISTENCIA TÉCNICA<br/><font size=10 color='#52606d'>"
                                  f"Nº trabajo {_e(inc.get('no_ot'))}</font>", _TIT)]],
                colWidths=[ANCHO * 0.45, ANCHO * 0.55])
    cab.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    story += [cab]

    # ---------- Datos de la OT (izquierda) y del cliente (derecha) ----------
    izq_w, der_w = ANCHO * 0.42, ANCHO * 0.58 - 4 * mm
    izq = _caja([
        [_campo("Fecha", fecha_ui(ot.get("fecha"))), _campo("Nº trabajo", inc.get("no_ot"), _B)],
        [_campo("Hora inicio", ot.get("hora_inicio")), _campo("Hora fin", ot.get("hora_fin"))],
        [_campo("Tipo de incidencia", inc.get("tipo_incidencia_nombre")), ""],
        [_campo("Estado del equipo", inc.get("estado_equipo_nombre")), ""],
    ], [izq_w / 2, izq_w / 2], [("SPAN", (0, 2), (1, 2)), ("SPAN", (0, 3), (1, 3))])

    d = direccion or {}
    nombre_cliente = cliente.get("nombre") or inc.get("cliente_nombre")
    if d.get("nombre") and d["nombre"] != nombre_cliente:
        nombre_cliente = f"{nombre_cliente}\n{d['nombre']}"
    der = _caja([
        [_campo("Cliente", nombre_cliente, _B), _campo("Nº cliente", cliente.get("no_cliente"))],
        [_campo("Dirección", d.get("direccion")), ""],
        [_campo("Contacto", cliente.get("contacto")), _campo("Teléfono", d.get("telefono") or cliente.get("telefono"))],
        [_campo("Email", d.get("email") or cliente.get("email")), ""],
    ], [der_w * 0.68, der_w * 0.32], [("SPAN", (0, 1), (1, 1)), ("SPAN", (0, 3), (1, 3))])

    fila = Table([[izq, "", der]], colWidths=[izq_w, 4 * mm, der_w])
    fila.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                              ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
                              ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    story += [fila, Spacer(1, 3 * mm)]

    # ---------- Equipo ----------
    story += [_caja([[
        _campo("Tipo de equipo", inc.get("tipo_equipo_nombre")),
        _campo("Marca", inc.get("marca_nombre")),
        _campo("Modelo", inc.get("modelo")),
        _campo("Nº serie", inc.get("no_serie")),
    ]], [ANCHO * 0.3, ANCHO * 0.2, ANCHO * 0.22, ANCHO * 0.28],
        [("LINEAFTER", (0, 0), (-2, -1), 0.4, _LINEA)]), Spacer(1, 3 * mm)]

    # ---------- Descripciones ----------
    desc_inc = ot.get("descripcion_incidencia") or inc.get("detalle")
    story += [_caja([[Paragraph("DESCRIPCIÓN DE LA INCIDENCIA", _ETQ)], [_p(desc_inc)]], [ANCHO],
                    fondo_cabecera=True), Spacer(1, 3 * mm)]
    asis = _p(ot.get("descripcion_asistencia"))
    story += [_caja([[Paragraph("DESCRIPCIÓN DE LA ASISTENCIA Y ACCIONES REALIZADAS", _ETQ)], [asis]], [ANCHO],
                    fondo_cabecera=True, altos=[None, _alto(asis, ANCHO, 32 * mm)]), Spacer(1, 3 * mm)]

    # ---------- Repuestos (mínimo 4 filas, como en Access) + fila de total ----------
    lineas = list(ot.get("lineas") or [])
    etq_r = ParagraphStyle("etqr", parent=_ETQ, alignment=2)
    filas_rep = [[Paragraph("REPUESTOS · COD. FABRICANTE / COD. AKRALAB / DESCRIPCIÓN", _ETQ),
                  Paragraph("PRECIO", etq_r), Paragraph("CANT.", ParagraphStyle("etqc", parent=_ETQ, alignment=1)),
                  Paragraph("TOTAL", etq_r)]]
    total_rep = 0.0
    for l in lineas:
        importe = float(l.get("cantidad") or 0) * float(l.get("precio") or 0)
        total_rep += importe
        filas_rep.append([_p(l.get("articulo")), _p(_eur(l.get("precio")), _R), _p(_num(l.get("cantidad")), _C),
                          _p(_eur(importe), _R)])
    while len(filas_rep) < 5:
        filas_rep.append([Paragraph("&nbsp;", _N)] + [""] * 3)
    filas_rep.append(["", "", Paragraph("TOTAL", etq_r), _p(_eur(total_rep), _BR)])
    story += [_caja(filas_rep, [ANCHO * 0.58, ANCHO * 0.15, ANCHO * 0.1, ANCHO * 0.17],
                    [("LINEBELOW", (0, 1), (-1, -3), 0.3, _LINEA), ("LINEAFTER", (0, 0), (-2, -2), 0.4, _LINEA),
                     ("LINEABOVE", (0, -1), (-1, -1), 0.6, _LINEA), ("BACKGROUND", (2, -1), (-1, -1), _FONDO),
                     ("SPAN", (0, -1), (1, -1)), ("VALIGN", (0, -1), (-1, -1), "MIDDLE")],
                    fondo_cabecera=True), Spacer(1, 3 * mm)]

    # ---------- Mano de obra y desplazamiento ----------
    fi_fe = inc.get("fi_fe") or ""
    etq_c = ParagraphStyle("etqc2", parent=_ETQ, alignment=1)
    story += [_caja([
        [Paragraph("COD. ARTÍCULO", _ETQ), Paragraph("DESCRIPCIÓN", _ETQ), Paragraph("CANTIDAD", etq_c),
         Paragraph("FI / FE", etq_c)],
        [_p(COD_HORA_TRABAJO), _p("Hora trabajo taller / in situ"), _p(_horas(ot.get("horas_trabajo")), _C), _p(fi_fe, _C)],
        [_p(COD_HORA_DESPLAZAMIENTO), _p("Hora desplazamiento"), _p(_hhmm_a_horas(ot.get("tiempo_desplazamiento")), _C),
         _p(fi_fe, _C)],
        [_p(COD_KM), _p("Kilómetros desplazamiento"), _p(_num(ot.get("km_desplazamiento")) if ot.get("km_desplazamiento")
                                                          else "", _C), _p(fi_fe, _C)],
    ], [ANCHO * 0.24, ANCHO * 0.44, ANCHO * 0.17, ANCHO * 0.15],
        [("LINEBELOW", (0, 1), (-1, -2), 0.3, _LINEA), ("LINEAFTER", (0, 0), (-2, -1), 0.3, _LINEA)],
        fondo_cabecera=True), Spacer(1, 4 * mm)]

    # ---------- Firmas ----------
    firma_w = (ANCHO - 4 * mm) / 2
    # Las dos cajas con la misma altura: la fila de datos deja hueco para firmar
    datos_tec = Paragraph(f"{_e(ot.get('tecnico_nombre'))}<br/>{_e(ot.get('tecnico_nif'))}", _N)
    datos_cli = _p(ot.get("firma_conforme"))
    img_firma = _imagen_firma(ot.get("firma_cliente"), firma_w - 10, 22 * mm)
    if img_firma:
        datos_cli = [datos_cli, img_firma]
    alto_datos = max(_alto(datos_tec, firma_w, 24 * mm), _alto(datos_cli, firma_w, 24 * mm))
    pie_tec = Paragraph("Firma técnico SAT", _PEQ)
    pie_cli = Paragraph(f"<b>Firma / sello cliente</b><br/>{_e(TEXTO_ACEPTACION)}", _PEQ)
    alto_pie = max(_alto(pie_tec, firma_w, 0), _alto(pie_cli, firma_w, 0))
    altos = [None, alto_datos, alto_pie]
    tecnico = _caja([[Paragraph("TÉCNICO SAT · NOMBRE, APELLIDOS Y NIF", _ETQ)], [datos_tec], [pie_tec]],
                    [firma_w], fondo_cabecera=True, altos=altos)
    cliente_f = _caja([[Paragraph("CLIENTE · NOMBRE, APELLIDOS, NIF Y CARGO", _ETQ)], [datos_cli], [pie_cli]],
                      [firma_w], fondo_cabecera=True, altos=altos)
    firmas = Table([[tecnico, "", cliente_f]], colWidths=[firma_w, 4 * mm, firma_w])
    firmas.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0),
                                ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    story.append(firmas)

    doc.build(story, onFirstPage=_pie, onLaterPages=_pie)
    return buffer.getvalue()


# =====================================================================
# PUBLICACIÓN: el PDF se guarda en memoria y se abre en otra pestaña
# =====================================================================
_PDFS: "OrderedDict[str, bytes]" = OrderedDict()
_PDFS_MAX = 50


def publicar_pdf(pdf: bytes, nombre: str) -> str:
    token = secrets.token_urlsafe(16)
    _PDFS[token] = pdf
    while len(_PDFS) > _PDFS_MAX:
        _PDFS.popitem(last=False)
    # El nombre va al final de la URL para que el visor del navegador lo use al descargar
    return f"/pdf/{token}/{quote(nombre)}"


@app.get("/pdf/{token}/{nombre}")
def _servir_pdf(token: str, nombre: str) -> Response:
    pdf = _PDFS.get(token)
    if pdf is None:
        raise HTTPException(status_code=404, detail="PDF no disponible")
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f"inline; filename*=UTF-8''{quote(nombre)}"})
