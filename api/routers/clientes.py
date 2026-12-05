# api/routers/clientes.py
from __future__ import annotations

from typing import List, Optional

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, selectinload

from api.conexion import get_db
from api.models import ClienteModel, DireccionModel, IncidenciaModel, UsuarioModel
from api.schemas import (
    ClienteCreateSchema, ClienteResponseSchema, ClienteResumenSchema, ClienteUpdateSchema,
    DireccionCreateSchema, DireccionResponseSchema, DireccionUpdateSchema,
)
from api.security import obtener_usuario_actual
from api.utils import commit_o_error, obtener_o_404, siguiente_entero

router = APIRouter(prefix="/clientes", tags=["Clientes y Direcciones"])


# =====================================================================
# CLIENTES
# =====================================================================
@router.get("", response_model=List[ClienteResumenSchema])
def listar_clientes(
        search: Optional[str] = None,
        activo: Optional[bool] = None,
        skip: int = 0,
        limit: int = Query(500, le=5000),
        db: Session = Depends(get_db),
        _: UsuarioModel = Depends(obtener_usuario_actual),
):
    """Lista clientes. `search` busca por nº cliente, nombre, contacto, teléfono o email."""
    query = db.query(ClienteModel)
    if search and search.strip():
        s = f"%{search.strip()}%"
        filtros = [
            ClienteModel.nombre.ilike(s),
            ClienteModel.contacto.ilike(s),
            ClienteModel.telefono.ilike(s),
            ClienteModel.email.ilike(s),
        ]
        if search.strip().isdigit():
            filtros.append(ClienteModel.no_cliente == int(search.strip()))
        query = query.filter(sa.or_(*filtros))
    if activo is not None:
        query = query.filter(ClienteModel.enable.is_(activo))
    return query.order_by(ClienteModel.nombre, ClienteModel.id).offset(skip).limit(limit).all()


@router.get("/siguiente-codigo", response_model=dict)
def siguiente_codigo_cliente(db: Session = Depends(get_db), _: UsuarioModel = Depends(obtener_usuario_actual)):
    return {"no_cliente": siguiente_entero(db, ClienteModel.no_cliente)}


@router.get("/{id_cliente}", response_model=ClienteResponseSchema)
def obtener_cliente(id_cliente: int, db: Session = Depends(get_db),
                    _: UsuarioModel = Depends(obtener_usuario_actual)):
    q = db.query(ClienteModel).options(selectinload(ClienteModel.direcciones))
    return obtener_o_404(db, ClienteModel, id_cliente, "Cliente", query=q)


@router.post("", response_model=ClienteResponseSchema, status_code=status.HTTP_201_CREATED)
def crear_cliente(cliente_in: ClienteCreateSchema, db: Session = Depends(get_db),
                  _: UsuarioModel = Depends(obtener_usuario_actual)):
    """Crea un cliente y, opcionalmente, sus direcciones alternativas."""
    datos = cliente_in.model_dump(exclude={"direcciones"}, exclude_none=True)

    if not datos.get("no_cliente"):
        datos["no_cliente"] = siguiente_entero(db, ClienteModel.no_cliente)
    elif db.query(ClienteModel.id).filter(ClienteModel.no_cliente == datos["no_cliente"]).first():
        raise HTTPException(status_code=409, detail=f"El número de cliente {datos['no_cliente']} ya existe.")

    cliente = ClienteModel(**datos)
    cliente.direcciones = [DireccionModel(**d.model_dump()) for d in cliente_in.direcciones]
    db.add(cliente)
    commit_o_error(db, "alta de cliente")
    db.refresh(cliente)
    return cliente


@router.put("/{id_cliente}", response_model=ClienteResponseSchema)
def actualizar_cliente(id_cliente: int, cliente_in: ClienteUpdateSchema, db: Session = Depends(get_db),
                       _: UsuarioModel = Depends(obtener_usuario_actual)):
    cliente = obtener_o_404(db, ClienteModel, id_cliente, "Cliente")
    datos = cliente_in.model_dump(exclude_unset=True)
    # Columnas NOT NULL: un null explícito no se aplica
    for clave in ("no_cliente", "nombre", "fecha_alta", "enable"):
        if clave in datos and datos[clave] is None:
            datos.pop(clave)

    nuevo_no = datos.get("no_cliente")
    if nuevo_no and nuevo_no != cliente.no_cliente:
        if db.query(ClienteModel.id).filter(ClienteModel.no_cliente == nuevo_no).first():
            raise HTTPException(status_code=409, detail="El número de cliente ya pertenece a otro registro.")

    for key, value in datos.items():
        setattr(cliente, key, value)
    commit_o_error(db, "actualización de cliente")
    db.refresh(cliente)
    return cliente


@router.delete("/{id_cliente}", status_code=status.HTTP_200_OK)
def desactivar_cliente(id_cliente: int, db: Session = Depends(get_db),
                       _: UsuarioModel = Depends(obtener_usuario_actual)):
    """Baja lógica (enable = FALSE): los clientes con incidencias no se borran."""
    cliente = obtener_o_404(db, ClienteModel, id_cliente, "Cliente")
    cliente.enable = False
    commit_o_error(db, "baja de cliente")
    return {"detail": f"Cliente {cliente.no_cliente} desactivado."}


# =====================================================================
# DIRECCIONES ALTERNATIVAS
# =====================================================================
@router.get("/{id_cliente}/direcciones", response_model=List[DireccionResponseSchema])
def listar_direcciones(id_cliente: int, db: Session = Depends(get_db),
                       _: UsuarioModel = Depends(obtener_usuario_actual)):
    obtener_o_404(db, ClienteModel, id_cliente, "Cliente")
    return db.query(DireccionModel).filter(DireccionModel.id_cliente == id_cliente).order_by(DireccionModel.id).all()


@router.post("/{id_cliente}/direcciones", response_model=DireccionResponseSchema,
             status_code=status.HTTP_201_CREATED)
def agregar_direccion(id_cliente: int, direccion_in: DireccionCreateSchema, db: Session = Depends(get_db),
                      _: UsuarioModel = Depends(obtener_usuario_actual)):
    obtener_o_404(db, ClienteModel, id_cliente, "Cliente")
    direccion = DireccionModel(id_cliente=id_cliente, **direccion_in.model_dump())
    db.add(direccion)
    commit_o_error(db, "alta de dirección")
    db.refresh(direccion)
    return direccion


@router.put("/direcciones/{id_direccion}", response_model=DireccionResponseSchema)
def editar_direccion(id_direccion: int, direccion_in: DireccionUpdateSchema, db: Session = Depends(get_db),
                     _: UsuarioModel = Depends(obtener_usuario_actual)):
    direccion = obtener_o_404(db, DireccionModel, id_direccion, "Dirección")
    datos = direccion_in.model_dump(exclude_unset=True)
    if "direccion" in datos and not datos["direccion"]:
        datos.pop("direccion")
    for key, value in datos.items():
        setattr(direccion, key, value)
    commit_o_error(db, "actualización de dirección")
    db.refresh(direccion)
    return direccion


@router.delete("/direcciones/{id_direccion}", status_code=status.HTTP_200_OK)
def eliminar_direccion(id_direccion: int, db: Session = Depends(get_db),
                       _: UsuarioModel = Depends(obtener_usuario_actual)):
    """Borra la dirección. Las incidencias que la usaban quedan con id_direccion = NULL."""
    direccion = obtener_o_404(db, DireccionModel, id_direccion, "Dirección")
    db.delete(direccion)
    commit_o_error(db, "borrado de dirección")
    return {"detail": f"Dirección {id_direccion} eliminada."}


@router.get("/{id_cliente}/incidencias/total", response_model=dict)
def total_incidencias_cliente(id_cliente: int, db: Session = Depends(get_db),
                              _: UsuarioModel = Depends(obtener_usuario_actual)):
    total = db.query(sa.func.count(IncidenciaModel.id)).filter(IncidenciaModel.id_cliente == id_cliente).scalar()
    return {"total": total}
