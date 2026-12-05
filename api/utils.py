# api/utils.py
# Lógica compartida entre routers: acceso a registros, commits seguros y numeración.
from __future__ import annotations

import logging
from datetime import date
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

logger = logging.getLogger("uvicorn.error")


# =====================================================================
# ACCESO Y PERSISTENCIA
# =====================================================================
def obtener_o_404(db: Session, model, id_: int, nombre: str = "Registro", query=None):
    """Devuelve el registro por id o lanza 404."""
    q = query if query is not None else db.query(model)
    obj = q.filter(model.id == id_).first()
    if obj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{nombre} no encontrado.")
    return obj


def validar_fk(db: Session, model, id_: Optional[int], nombre: str) -> None:
    """400 si se envía un id de catálogo/cliente que no existe (evita el error genérico de FK)."""
    if id_ is not None and db.get(model, id_) is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"{nombre} {id_} no existe.")


def commit_o_error(db: Session, contexto: str) -> None:
    """Commit con rollback y errores limpios (409 en conflictos, 500 genérico)."""
    try:
        db.commit()
    except IntegrityError as e:
        db.rollback()
        logger.warning(f"Conflicto de integridad en {contexto}: {e.orig}")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Conflicto de datos en {contexto}: valor duplicado o registro en uso.",
        )
    except Exception as e:
        db.rollback()
        logger.exception(f"Error interno en {contexto}: {e}")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                            detail=f"Error interno en {contexto}.")


# =====================================================================
# NUMERACIÓN AUTOMÁTICA
# =====================================================================
def siguiente_entero(db: Session, columna) -> int:
    """Siguiente número para columnas enteras (no_cliente): MAX + 1."""
    return (db.query(func.max(columna)).scalar() or 0) + 1


def siguiente_numero_ot(db: Session, columna, fecha: Optional[date] = None) -> str:
    """Serie anual de OT heredada de Access: AAAA-NNNNNN (2026-000001)."""
    anio = (fecha or date.today()).year
    base = f"{anio}-"
    ultimo = db.query(func.max(columna)).filter(columna.like(f"{base}%")).scalar()
    n = 1
    if ultimo:
        try:
            n = int(ultimo.rsplit("-", 1)[1]) + 1
        except (ValueError, IndexError):
            n = 1
    return f"{base}{n:06d}"
