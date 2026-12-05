# api/routers/catalogos.py
# CRUD genérico de catálogos (marcas, tipos de equipo, estados...) y de técnicos.
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from api.conexion import get_db
from api.models import CATALOGOS, EstadoIncidenciaModel, TecnicoModel, UsuarioModel
from api.schemas import (
    CatalogoCreateSchema, CatalogoResponseSchema, CatalogoUpdateSchema,
    TecnicoCreateSchema, TecnicoResponseSchema, TecnicoUpdateSchema,
)
from api.security import obtener_usuario_actual
from api.utils import commit_o_error, obtener_o_404

router = APIRouter(prefix="/catalogos", tags=["Catálogos y técnicos"])


def _modelo(tipo: str):
    if tipo not in CATALOGOS:
        raise HTTPException(status_code=404, detail=f"Catálogo '{tipo}' no existe. "
                                                    f"Disponibles: {', '.join(CATALOGOS)}.")
    return CATALOGOS[tipo][0]


def _limpiar(model, datos: dict) -> dict:
    """es_final solo existe en estados de incidencia; en el resto se ignora."""
    if model is not EstadoIncidenciaModel or datos.get("es_final") is None:
        datos.pop("es_final", None)
    return datos


@router.get("", response_model=dict)
def listar_tipos_catalogo(_: UsuarioModel = Depends(obtener_usuario_actual)):
    """Clave -> etiqueta de los catálogos disponibles."""
    return {clave: etiqueta for clave, (_m, etiqueta) in CATALOGOS.items()}


# =====================================================================
# TÉCNICOS (antes de /{tipo} para que no los capture la ruta genérica)
# =====================================================================
@router.get("/tecnicos", response_model=List[TecnicoResponseSchema])
def listar_tecnicos(activo: Optional[bool] = None, db: Session = Depends(get_db),
                    _: UsuarioModel = Depends(obtener_usuario_actual)):
    q = db.query(TecnicoModel)
    if activo is not None:
        q = q.filter(TecnicoModel.enable.is_(activo))
    return q.order_by(TecnicoModel.nombre).all()


@router.post("/tecnicos", response_model=TecnicoResponseSchema, status_code=status.HTTP_201_CREATED)
def crear_tecnico(tecnico_in: TecnicoCreateSchema, db: Session = Depends(get_db),
                  _: UsuarioModel = Depends(obtener_usuario_actual)):
    tecnico = TecnicoModel(**tecnico_in.model_dump())
    db.add(tecnico)
    commit_o_error(db, "alta de técnico")
    db.refresh(tecnico)
    return tecnico


@router.put("/tecnicos/{id_tecnico}", response_model=TecnicoResponseSchema)
def actualizar_tecnico(id_tecnico: int, tecnico_in: TecnicoUpdateSchema, db: Session = Depends(get_db),
                       _: UsuarioModel = Depends(obtener_usuario_actual)):
    tecnico = obtener_o_404(db, TecnicoModel, id_tecnico, "Técnico")
    for key, value in tecnico_in.model_dump(exclude_unset=True).items():
        if key in ("nombre", "enable") and value is None:
            continue
        setattr(tecnico, key, value)
    commit_o_error(db, "actualización de técnico")
    db.refresh(tecnico)
    return tecnico


# =====================================================================
# CATÁLOGOS GENÉRICOS
# =====================================================================
@router.get("/{tipo}", response_model=List[CatalogoResponseSchema])
def listar_catalogo(tipo: str, activo: Optional[bool] = None, db: Session = Depends(get_db),
                    _: UsuarioModel = Depends(obtener_usuario_actual)):
    model = _modelo(tipo)
    q = db.query(model)
    if activo is not None:
        q = q.filter(model.enable.is_(activo))
    return q.order_by(model.orden, model.nombre).all()


@router.post("/{tipo}", response_model=CatalogoResponseSchema, status_code=status.HTTP_201_CREATED)
def crear_elemento(tipo: str, item_in: CatalogoCreateSchema, db: Session = Depends(get_db),
                   _: UsuarioModel = Depends(obtener_usuario_actual)):
    model = _modelo(tipo)
    item = model(**_limpiar(model, item_in.model_dump()))
    db.add(item)
    commit_o_error(db, f"alta en {tipo}")
    db.refresh(item)
    return item


@router.put("/{tipo}/{id_item}", response_model=CatalogoResponseSchema)
def actualizar_elemento(tipo: str, id_item: int, item_in: CatalogoUpdateSchema, db: Session = Depends(get_db),
                        _: UsuarioModel = Depends(obtener_usuario_actual)):
    model = _modelo(tipo)
    item = obtener_o_404(db, model, id_item, "Elemento")
    datos = _limpiar(model, item_in.model_dump(exclude_unset=True))
    for key, value in datos.items():
        if value is None:
            continue
        setattr(item, key, value)
    commit_o_error(db, f"actualización en {tipo}")
    db.refresh(item)
    return item


@router.delete("/{tipo}/{id_item}", status_code=status.HTTP_200_OK)
def eliminar_elemento(tipo: str, id_item: int, db: Session = Depends(get_db),
                      _: UsuarioModel = Depends(obtener_usuario_actual)):
    """Borra el elemento; si está en uso por alguna incidencia devuelve 409 (desactívalo en su lugar)."""
    model = _modelo(tipo)
    item = obtener_o_404(db, model, id_item, "Elemento")
    db.delete(item)
    commit_o_error(db, f"borrado en {tipo}")
    return {"detail": f"'{item.nombre}' eliminado."}
