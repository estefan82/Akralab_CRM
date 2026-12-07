# api/routers/incidencias.py
# Incidencias (cabecera), sus observaciones y sus órdenes de trabajo con líneas de artículos.
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import List, Optional

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, selectinload

from api.conexion import get_db
from api.models import (
    ClienteModel, DireccionModel, EstadoEquipoModel, EstadoIncidenciaModel, IncidenciaModel, MarcaModel,
    ObservacionModel, OrdenTrabajoModel, OtLineaModel, TallerModel, TecnicoModel, TipoEquipoModel,
    TipoIncidenciaModel, UsuarioModel,
)
from api.routers.auth import solo_admin
from api.schemas import (
    FechaIn, IncidenciaCreateSchema, IncidenciaResponseSchema, IncidenciaResumenSchema, IncidenciaUpdateSchema,
    ObservacionCreateSchema, ObservacionResponseSchema, OrdenTrabajoCreateSchema, OrdenTrabajoResponseSchema,
    OrdenTrabajoUpdateSchema, parse_flex_date, parse_hora,
)
from api.security import obtener_usuario_actual
from api.utils import commit_o_error, obtener_o_404, siguiente_numero_ot, validar_fk

router = APIRouter(prefix="/incidencias", tags=["Incidencias y órdenes de trabajo"])

# Campo FK -> (modelo, nombre para el mensaje de error)
_FKS = {
    "id_cliente": (ClienteModel, "Cliente"),
    "id_direccion": (DireccionModel, "Dirección"),
    "id_tipo_equipo": (TipoEquipoModel, "Tipo de equipo"),
    "id_marca": (MarcaModel, "Marca"),
    "id_estado_incidencia": (EstadoIncidenciaModel, "Estado de incidencia"),
    "id_taller": (TallerModel, "Taller"),
    "id_tipo_incidencia": (TipoIncidenciaModel, "Tipo de incidencia"),
    "id_estado_equipo": (EstadoEquipoModel, "Estado de equipo"),
}


def _validar_fks(db: Session, datos: dict) -> None:
    for campo, (model, nombre) in _FKS.items():
        validar_fk(db, model, datos.get(campo), nombre)


def _fecha_fin_por_estado(db: Session, datos: dict, estado_anterior: Optional[int],
                          fecha_fin_actual: Optional[date]) -> None:
    """Al pasar a un estado final, pone hoy como fecha de fin si no se ha indicado otra.
    Al reabrir (de final a no final) la vacía, para que vuelva a salir en pendientes,
    salvo que en la misma petición se haya escrito una fecha distinta."""
    id_estado = datos.get("id_estado_incidencia")
    if id_estado is None or id_estado == estado_anterior:
        return
    nuevo = db.get(EstadoIncidenciaModel, id_estado)
    anterior = db.get(EstadoIncidenciaModel, estado_anterior) if estado_anterior else None
    fecha_fin = datos.get("fecha_fin", fecha_fin_actual)
    if nuevo is not None and nuevo.es_final:
        if fecha_fin is None:
            datos["fecha_fin"] = date.today()
    elif anterior is not None and anterior.es_final and fecha_fin == fecha_fin_actual:
        datos["fecha_fin"] = None


def _validar_direccion_de_cliente(db: Session, id_direccion: Optional[int], id_cliente: int) -> None:
    if id_direccion is None:
        return
    d = db.get(DireccionModel, id_direccion)
    if d is None or d.id_cliente != id_cliente:
        raise HTTPException(status_code=400, detail="La dirección no pertenece al cliente.")


# =====================================================================
# INCIDENCIAS
# =====================================================================
@router.get("", response_model=List[IncidenciaResumenSchema])
def listar_incidencias(
        search: Optional[str] = None,
        id_cliente: Optional[int] = None,
        id_estado: Optional[int] = None,
        pendientes: Optional[bool] = None,
        desde: Optional[str] = None,
        hasta: Optional[str] = None,
        skip: int = 0,
        limit: int = Query(500, le=5000),
        db: Session = Depends(get_db),
        _: UsuarioModel = Depends(obtener_usuario_actual),
):
    """Lista incidencias. `search` busca por nº OT, cliente, modelo o nº de serie.
    `pendientes=true` = sin fecha de fin, igual que la consulta "Incidencias Pendientes" de Access;
    `pendientes=false` = con fecha de fin."""
    q = db.query(IncidenciaModel)
    if search and search.strip():
        s = f"%{search.strip()}%"
        filtros = [
            IncidenciaModel.no_ot.ilike(s),
            IncidenciaModel.modelo.ilike(s),
            IncidenciaModel.no_serie.ilike(s),
            IncidenciaModel.cliente.has(ClienteModel.nombre.ilike(s)),
        ]
        if search.strip().isdigit():
            filtros.append(IncidenciaModel.cliente.has(ClienteModel.no_cliente == int(search.strip())))
        q = q.filter(sa.or_(*filtros))
    if id_cliente:
        q = q.filter(IncidenciaModel.id_cliente == id_cliente)
    if id_estado:
        q = q.filter(IncidenciaModel.id_estado_incidencia == id_estado)
    if pendientes is not None:
        q = q.filter(IncidenciaModel.fecha_fin.is_(None) if pendientes else IncidenciaModel.fecha_fin.is_not(None))
    if d := parse_flex_date(desde):
        q = q.filter(IncidenciaModel.fecha_inicio >= d)
    if h := parse_flex_date(hasta):
        q = q.filter(IncidenciaModel.fecha_inicio <= h)
    return q.order_by(IncidenciaModel.fecha_inicio.desc(), IncidenciaModel.id.desc()).offset(skip).limit(limit).all()


@router.get("/siguiente-ot", response_model=dict)
def siguiente_ot(fecha: FechaIn = None, db: Session = Depends(get_db),
                 _: UsuarioModel = Depends(obtener_usuario_actual)):
    return {"no_ot": siguiente_numero_ot(db, IncidenciaModel.no_ot, fecha)}


@router.get("/{id_incidencia}", response_model=IncidenciaResponseSchema)
def obtener_incidencia(id_incidencia: int, db: Session = Depends(get_db),
                       _: UsuarioModel = Depends(obtener_usuario_actual)):
    q = db.query(IncidenciaModel).options(selectinload(IncidenciaModel.observaciones))
    return obtener_o_404(db, IncidenciaModel, id_incidencia, "Incidencia", query=q)


@router.post("", response_model=IncidenciaResponseSchema, status_code=status.HTTP_201_CREATED)
def crear_incidencia(inc_in: IncidenciaCreateSchema, db: Session = Depends(get_db),
                     usuario: UsuarioModel = Depends(obtener_usuario_actual)):
    datos = inc_in.model_dump()
    datos["fecha_inicio"] = datos.get("fecha_inicio") or date.today()
    _validar_fks(db, datos)
    _validar_direccion_de_cliente(db, datos.get("id_direccion"), datos["id_cliente"])

    if not datos.get("id_estado_incidencia"):
        primero = db.query(EstadoIncidenciaModel).filter(EstadoIncidenciaModel.enable.is_(True)) \
            .order_by(EstadoIncidenciaModel.orden, EstadoIncidenciaModel.id).first()
        if primero is None:
            raise HTTPException(status_code=400, detail="No hay estados de incidencia definidos.")
        datos["id_estado_incidencia"] = primero.id
    _fecha_fin_por_estado(db, datos, None, None)

    no_ot = (datos.get("no_ot") or "").strip()
    if not no_ot:
        datos["no_ot"] = siguiente_numero_ot(db, IncidenciaModel.no_ot, datos["fecha_inicio"])
    elif db.query(IncidenciaModel.id).filter(IncidenciaModel.no_ot == no_ot).first():
        raise HTTPException(status_code=409, detail=f"La OT {no_ot} ya existe.")
    else:
        datos["no_ot"] = no_ot

    inc = IncidenciaModel(**datos, id_usuario=usuario.id)
    db.add(inc)
    commit_o_error(db, "alta de incidencia")
    db.refresh(inc)
    return inc


@router.put("/{id_incidencia}", response_model=IncidenciaResponseSchema)
def actualizar_incidencia(id_incidencia: int, inc_in: IncidenciaUpdateSchema, db: Session = Depends(get_db),
                          _: UsuarioModel = Depends(obtener_usuario_actual)):
    inc = obtener_o_404(db, IncidenciaModel, id_incidencia, "Incidencia")
    datos = inc_in.model_dump(exclude_unset=True)
    for clave in ("no_ot", "id_cliente", "fecha_inicio", "id_estado_incidencia", "hotline"):
        if clave in datos and datos[clave] in (None, ""):
            datos.pop(clave)
    _validar_fks(db, datos)
    _validar_direccion_de_cliente(db, datos.get("id_direccion", inc.id_direccion),
                                  datos.get("id_cliente", inc.id_cliente))
    _fecha_fin_por_estado(db, datos, inc.id_estado_incidencia, inc.fecha_fin)

    nuevo_ot = datos.get("no_ot")
    if nuevo_ot and nuevo_ot != inc.no_ot:
        if db.query(IncidenciaModel.id).filter(IncidenciaModel.no_ot == nuevo_ot).first():
            raise HTTPException(status_code=409, detail=f"La OT {nuevo_ot} ya existe.")

    for key, value in datos.items():
        setattr(inc, key, value)
    commit_o_error(db, "actualización de incidencia")
    db.refresh(inc)
    return inc


@router.delete("/{id_incidencia}", status_code=status.HTTP_200_OK)
def eliminar_incidencia(id_incidencia: int, db: Session = Depends(get_db), _: UsuarioModel = Depends(solo_admin)):
    """Borrado físico (solo admin): arrastra observaciones y órdenes de trabajo."""
    inc = obtener_o_404(db, IncidenciaModel, id_incidencia, "Incidencia")
    db.delete(inc)
    commit_o_error(db, "borrado de incidencia")
    return {"detail": f"Incidencia {inc.no_ot} eliminada."}


# =====================================================================
# OBSERVACIONES
# =====================================================================
@router.post("/{id_incidencia}/observaciones", response_model=ObservacionResponseSchema,
             status_code=status.HTTP_201_CREATED)
def agregar_observacion(id_incidencia: int, obs_in: ObservacionCreateSchema, db: Session = Depends(get_db),
                        usuario: UsuarioModel = Depends(obtener_usuario_actual)):
    obtener_o_404(db, IncidenciaModel, id_incidencia, "Incidencia")
    obs = ObservacionModel(id_incidencia=id_incidencia, texto=obs_in.texto.strip(), id_usuario=usuario.id)
    db.add(obs)
    commit_o_error(db, "alta de observación")
    db.refresh(obs)
    return obs


@router.delete("/observaciones/{id_observacion}", status_code=status.HTTP_200_OK)
def eliminar_observacion(id_observacion: int, db: Session = Depends(get_db),
                         _: UsuarioModel = Depends(obtener_usuario_actual)):
    obs = obtener_o_404(db, ObservacionModel, id_observacion, "Observación")
    db.delete(obs)
    commit_o_error(db, "borrado de observación")
    return {"detail": "Observación eliminada."}


# =====================================================================
# ÓRDENES DE TRABAJO
# =====================================================================
def _horas_trabajo(ot: OrdenTrabajoModel) -> None:
    """Con hora de inicio y de fin, las horas de trabajo se calculan solas (decimales, 2 cifras).
    Sin alguna de las dos se respeta el valor guardado (OT antiguas migradas de Access)."""
    inicio, fin = parse_hora(ot.hora_inicio), parse_hora(ot.hora_fin)
    if inicio is None or fin is None:
        return
    minutos = (fin.hour * 60 + fin.minute) - (inicio.hour * 60 + inicio.minute)
    if minutos <= 0:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                            detail="La hora de fin debe ser posterior a la hora de inicio.")
    ot.horas_trabajo = (Decimal(minutos) / 60).quantize(Decimal("0.01"))


def _lineas(lineas_in) -> list[OtLineaModel]:
    return [OtLineaModel(articulo=l.articulo.strip(), cantidad=l.cantidad, precio=l.precio,
                         orden=l.orden or i + 1)
            for i, l in enumerate(lineas_in) if l.articulo.strip()]


@router.get("/{id_incidencia}/ordenes", response_model=List[OrdenTrabajoResponseSchema])
def listar_ordenes(id_incidencia: int, db: Session = Depends(get_db),
                   _: UsuarioModel = Depends(obtener_usuario_actual)):
    obtener_o_404(db, IncidenciaModel, id_incidencia, "Incidencia")
    return db.query(OrdenTrabajoModel).filter(OrdenTrabajoModel.id_incidencia == id_incidencia) \
        .order_by(OrdenTrabajoModel.fecha, OrdenTrabajoModel.id).all()


@router.post("/{id_incidencia}/ordenes", response_model=OrdenTrabajoResponseSchema,
             status_code=status.HTTP_201_CREATED)
def crear_orden(id_incidencia: int, ot_in: OrdenTrabajoCreateSchema, db: Session = Depends(get_db),
                _: UsuarioModel = Depends(obtener_usuario_actual)):
    obtener_o_404(db, IncidenciaModel, id_incidencia, "Incidencia")
    validar_fk(db, TecnicoModel, ot_in.id_tecnico, "Técnico")
    datos = ot_in.model_dump(exclude={"lineas"})
    datos["fecha"] = datos.get("fecha") or date.today()
    ot = OrdenTrabajoModel(id_incidencia=id_incidencia, **datos)
    _horas_trabajo(ot)
    ot.lineas = _lineas(ot_in.lineas)
    db.add(ot)
    commit_o_error(db, "alta de orden de trabajo")
    db.refresh(ot)
    return ot


@router.put("/ordenes/{id_ot}", response_model=OrdenTrabajoResponseSchema)
def actualizar_orden(id_ot: int, ot_in: OrdenTrabajoUpdateSchema, db: Session = Depends(get_db),
                     _: UsuarioModel = Depends(obtener_usuario_actual)):
    ot = obtener_o_404(db, OrdenTrabajoModel, id_ot, "Orden de trabajo")
    datos = ot_in.model_dump(exclude_unset=True, exclude={"lineas"})
    validar_fk(db, TecnicoModel, datos.get("id_tecnico"), "Técnico")
    for clave in ("fecha", "horas_trabajo", "km_desplazamiento"):
        if clave in datos and datos[clave] is None:
            datos.pop(clave)
    for key, value in datos.items():
        setattr(ot, key, value)
    _horas_trabajo(ot)
    if ot_in.lineas is not None:
        ot.lineas.clear()                 # delete-orphan borra las antiguas
        ot.lineas.extend(_lineas(ot_in.lineas))
    commit_o_error(db, "actualización de orden de trabajo")
    db.refresh(ot)
    return ot


@router.delete("/ordenes/{id_ot}", status_code=status.HTTP_200_OK)
def eliminar_orden(id_ot: int, db: Session = Depends(get_db), _: UsuarioModel = Depends(obtener_usuario_actual)):
    ot = obtener_o_404(db, OrdenTrabajoModel, id_ot, "Orden de trabajo")
    db.delete(ot)
    commit_o_error(db, "borrado de orden de trabajo")
    return {"detail": "Orden de trabajo eliminada."}
