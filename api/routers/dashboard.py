# api/routers/dashboard.py
# KPI y series agregadas de incidencias para el dashboard, y preferencias del dashboard por usuario.
# Todas las agregaciones se hacen en MySQL (COUNT + GROUP BY) filtrando por fecha_inicio (indexada).
from __future__ import annotations

from datetime import date, timedelta
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import ValidationError
from sqlalchemy import func
from sqlalchemy.orm import Session

from api.conexion import get_db
from api.models import (
    ClienteModel, DashboardConfigModel, EstadoEquipoModel, EstadoIncidenciaModel, IncidenciaModel, MarcaModel,
    TallerModel, TipoEquipoModel, TipoIncidenciaModel, UsuarioModel,
)
from api.schemas import DashboardConfigSchema, DimensionDashboard, parse_flex_date
from api.security import obtener_usuario_actual
from api.utils import commit_o_error

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

Escala = Literal["dia", "mes", "anio"]
MAX_DIAS_ESCALA_DIA = 400
SIN_ASIGNAR = "Sin asignar"

# Dimensión -> (modelo de catálogo a unir, columna FK en incidencias); None = columna propia de la incidencia
_DIM_CATALOGO = {
    "estado": (EstadoIncidenciaModel, IncidenciaModel.id_estado_incidencia),
    "tipo_incidencia": (TipoIncidenciaModel, IncidenciaModel.id_tipo_incidencia),
    "taller": (TallerModel, IncidenciaModel.id_taller),
    "tipo_equipo": (TipoEquipoModel, IncidenciaModel.id_tipo_equipo),
    "marca": (MarcaModel, IncidenciaModel.id_marca),
    "estado_equipo": (EstadoEquipoModel, IncidenciaModel.id_estado_equipo),
    "cliente": (ClienteModel, IncidenciaModel.id_cliente),
}
_DIM_COLUMNA = {"te_ti": IncidenciaModel.te_ti, "fi_fe": IncidenciaModel.fi_fe, "hotline": IncidenciaModel.hotline}

_MESES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]


# =====================================================================
# UTILIDADES
# =====================================================================
def _rango(desde: Optional[str], hasta: Optional[str]) -> tuple[date, date]:
    """Rango de fechas de la consulta. Por defecto, el año actual."""
    hoy = date.today()
    d = parse_flex_date(desde) if desde else date(hoy.year, 1, 1)
    h = parse_flex_date(hasta) if hasta else date(hoy.year, 12, 31)
    if d is None or h is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Fecha no válida.")
    if d > h:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                            detail="La fecha 'desde' no puede ser posterior a 'hasta'.")
    return d, h


def _filtrar(q, d: date, h: date, estados: List[int]):
    q = q.filter(IncidenciaModel.fecha_inicio.between(d, h))
    if estados:
        q = q.filter(IncidenciaModel.id_estado_incidencia.in_(estados))
    return q


def _periodos(d: date, h: date, escala: str) -> list[tuple]:
    """Lista completa de periodos del rango (para rellenar con 0 los que no tienen incidencias)."""
    if escala == "anio":
        return [(a,) for a in range(d.year, h.year + 1)]
    if escala == "mes":
        res, a, m = [], d.year, d.month
        while (a, m) <= (h.year, h.month):
            res.append((a, m))
            a, m = (a + 1, 1) if m == 12 else (a, m + 1)
        return res
    return [(d + timedelta(days=i),) for i in range((h - d).days + 1)]


def _etiqueta(clave: tuple, escala: str, varios_anios: bool) -> str:
    if escala == "anio":
        return str(clave[0])
    if escala == "mes":
        return f"{_MESES[clave[1] - 1]} {clave[0]}" if varios_anios else _MESES[clave[1] - 1]
    f: date = clave[0]
    return f.strftime("%d/%m/%Y") if varios_anios else f.strftime("%d/%m")


def _estados_catalogo(db: Session) -> list[EstadoIncidenciaModel]:
    return db.query(EstadoIncidenciaModel).order_by(EstadoIncidenciaModel.orden, EstadoIncidenciaModel.id).all()


# =====================================================================
# KPI
# =====================================================================
@router.get("/resumen")
def resumen(desde: Optional[str] = None, hasta: Optional[str] = None, db: Session = Depends(get_db),
            _: UsuarioModel = Depends(obtener_usuario_actual)):
    """Total de incidencias del rango y desglose por estado. Devuelve TODOS los estados del catálogo en su orden
    (también desactivados y con 0): la posición fija de cada estado es la que decide su color en la web."""
    d, h = _rango(desde, hasta)
    conteo = dict(_filtrar(db.query(IncidenciaModel.id_estado_incidencia, func.count(IncidenciaModel.id)), d, h, [])
                  .group_by(IncidenciaModel.id_estado_incidencia).all())
    estados = [{"id": e.id, "nombre": e.nombre, "orden": e.orden, "es_final": bool(e.es_final),
                "enable": bool(e.enable), "total": conteo.get(e.id, 0)}
               for e in _estados_catalogo(db)]
    return {"desde": d.isoformat(), "hasta": h.isoformat(), "total": sum(conteo.values()), "estados": estados}


# =====================================================================
# EVOLUCIÓN TEMPORAL (barras / líneas)
# =====================================================================
@router.get("/evolucion")
def evolucion(desde: Optional[str] = None, hasta: Optional[str] = None, escala: Escala = "mes",
              estados: List[int] = Query(default=[]), db: Session = Depends(get_db),
              _: UsuarioModel = Depends(obtener_usuario_actual)):
    """Nº de incidencias por periodo (día, mes o año) y por estado, con los periodos vacíos a 0."""
    d, h = _rango(desde, hasta)
    if escala == "dia" and (h - d).days > MAX_DIAS_ESCALA_DIA:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                            detail=f"La escala diaria admite como máximo {MAX_DIAS_ESCALA_DIA} días.")
    col = IncidenciaModel.fecha_inicio
    claves = {"anio": [func.year(col)], "mes": [func.year(col), func.month(col)], "dia": [col]}[escala]
    filas = _filtrar(db.query(*claves, IncidenciaModel.id_estado_incidencia, func.count(IncidenciaModel.id)),
                     d, h, estados).group_by(*claves, IncidenciaModel.id_estado_incidencia).all()

    conteo: dict[int, dict[tuple, int]] = {}
    for *clave, id_estado, n in filas:
        conteo.setdefault(id_estado, {})[tuple(int(c) if not isinstance(c, date) else c for c in clave)] = n

    periodos = _periodos(d, h, escala)
    varios = d.year != h.year
    series = [{"id": e.id, "nombre": e.nombre, "valores": [conteo.get(e.id, {}).get(p, 0) for p in periodos]}
              for e in _estados_catalogo(db)
              if (not estados or e.id in estados) and (e.enable or e.id in conteo)]
    return {"escala": escala, "periodos": [_etiqueta(p, escala, varios) for p in periodos], "series": series}


# =====================================================================
# DISTRIBUCIÓN POR DIMENSIÓN (pastel / barras)
# =====================================================================
@router.get("/distribucion")
def distribucion(dimension: DimensionDashboard = "estado", desde: Optional[str] = None,
                 hasta: Optional[str] = None, estados: List[int] = Query(default=[]),
                 limite: int = Query(default=8, ge=3, le=20), db: Session = Depends(get_db),
                 _: UsuarioModel = Depends(obtener_usuario_actual)):
    """Nº de incidencias agrupadas por una dimensión. Las categorías que pasan de `limite` se suman en "Otros"."""
    if dimension == "periodo":
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                            detail="Para el periodo usa /dashboard/evolucion.")
    d, h = _rango(desde, hasta)
    n = func.count(IncidenciaModel.id)
    if dimension in _DIM_CATALOGO:
        modelo, fk = _DIM_CATALOGO[dimension]
        q = db.query(fk, modelo.nombre, n).select_from(IncidenciaModel).outerjoin(modelo, modelo.id == fk)
        agrupar = (fk, modelo.nombre)
    else:
        columna = _DIM_COLUMNA[dimension]
        q = db.query(columna.label("clave"), columna.label("texto"), n)
        agrupar = (columna,)
    filas = _filtrar(q, d, h, estados).group_by(*agrupar).order_by(n.desc()).all()

    def nombre(clave, texto) -> str:
        if dimension == "hotline":
            return "Hotline" if clave else "Sin hotline"
        return str(texto) if texto not in (None, "") else SIN_ASIGNAR

    items = [{"clave": clave if not isinstance(clave, bool) else int(clave), "nombre": nombre(clave, texto),
              "total": total} for clave, texto, total in filas]
    # Con un hueco para "Otros", se muestran limite - 1 categorías
    visibles, resto = (items, []) if len(items) <= limite else (items[:limite - 1], items[limite - 1:])
    return {"dimension": dimension, "items": visibles, "otros": sum(i["total"] for i in resto),
            "total": sum(i["total"] for i in items)}


# =====================================================================
# PREFERENCIAS POR USUARIO
# =====================================================================
@router.get("/config", response_model=DashboardConfigSchema)
def leer_config(db: Session = Depends(get_db), usuario: UsuarioModel = Depends(obtener_usuario_actual)):
    fila = db.get(DashboardConfigModel, usuario.id)
    if fila is None:
        return DashboardConfigSchema()
    try:
        return DashboardConfigSchema.model_validate(fila.config)
    except ValidationError:          # Configuración antigua o dañada: se usan los valores por defecto
        return DashboardConfigSchema()


@router.put("/config", response_model=DashboardConfigSchema)
def guardar_config(cfg: DashboardConfigSchema, db: Session = Depends(get_db),
                   usuario: UsuarioModel = Depends(obtener_usuario_actual)):
    ids = [g.id for g in cfg.personalizados]
    if len(ids) != len(set(ids)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Hay gráficos personalizados con id repetido.")
    fila = db.get(DashboardConfigModel, usuario.id)
    if fila is None:
        db.add(DashboardConfigModel(id_usuario=usuario.id, config=cfg.model_dump()))
    else:
        fila.config = cfg.model_dump()
    commit_o_error(db, "guardado de la configuración del dashboard")
    return cfg
