from __future__ import annotations

from datetime import date
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from api.conexion import get_db
from api.models import UsuarioModel
from api.schemas import TokenSchema, UsuarioCreateSchema, UsuarioResponseSchema, UsuarioUpdateSchema
from api.security import crear_access_token, obtener_password_hash, obtener_usuario_actual, verificar_password
from api.utils import commit_o_error, obtener_o_404

router = APIRouter(tags=["Autenticación"])


def solo_admin(usuario_actual: UsuarioModel = Depends(obtener_usuario_actual)) -> UsuarioModel:
    if usuario_actual.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acceso denegado.")
    return usuario_actual


@router.post("/token", response_model=TokenSchema)
def login_para_obtener_token(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    usuario = db.query(UsuarioModel).filter(UsuarioModel.username == form_data.username).first()
    if not usuario or not verificar_password(form_data.password, usuario.password_hash):
        raise HTTPException(status_code=401, detail="Credenciales incorrectas")
    if not usuario.enable:
        raise HTTPException(status_code=403, detail="Usuario desactivado")

    access_token = crear_access_token(data={"sub": usuario.username, "role": usuario.role})
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/users/me", response_model=UsuarioResponseSchema)
def usuario_actual(usuario_actual: UsuarioModel = Depends(obtener_usuario_actual)):
    return usuario_actual


@router.get("/users", response_model=List[UsuarioResponseSchema])
def listar_usuarios(db: Session = Depends(get_db), _: UsuarioModel = Depends(solo_admin)):
    return db.query(UsuarioModel).order_by(UsuarioModel.username).all()


@router.post("/register", response_model=UsuarioResponseSchema, status_code=status.HTTP_201_CREATED)
def registrar_usuario(usuario_in: UsuarioCreateSchema, db: Session = Depends(get_db),
                      _: UsuarioModel = Depends(solo_admin)):
    if db.query(UsuarioModel).filter(UsuarioModel.username == usuario_in.username).first():
        raise HTTPException(status_code=409, detail="El usuario ya existe.")

    nuevo = UsuarioModel(
        username=usuario_in.username,
        password_hash=obtener_password_hash(usuario_in.password),
        role=usuario_in.role,
        fecha_alta=date.today(),
        enable=usuario_in.enable,
    )
    db.add(nuevo)
    commit_o_error(db, "alta de usuario")
    db.refresh(nuevo)
    return nuevo


@router.put("/users/{id_usuario}", response_model=UsuarioResponseSchema)
def modificar_usuario(id_usuario: int, usuario_in: UsuarioUpdateSchema, db: Session = Depends(get_db),
                      _: UsuarioModel = Depends(solo_admin)):
    usuario_db = obtener_o_404(db, UsuarioModel, id_usuario, "Usuario")

    datos = usuario_in.model_dump(exclude_unset=True)
    password = datos.pop("password", None)
    if password:
        usuario_db.password_hash = obtener_password_hash(password)
    for key, value in datos.items():
        setattr(usuario_db, key, value)

    commit_o_error(db, "modificación de usuario")
    db.refresh(usuario_db)
    return usuario_db


@router.delete("/users/{id_usuario}", status_code=status.HTTP_200_OK)
def desactivar_usuario(id_usuario: int, db: Session = Depends(get_db),
                       usuario_actual: UsuarioModel = Depends(solo_admin)):
    """Desactiva el usuario (no se borra: está referenciado en documentos)."""
    usuario_db = obtener_o_404(db, UsuarioModel, id_usuario, "Usuario")
    if usuario_db.id == usuario_actual.id:
        raise HTTPException(status_code=400, detail="No puedes desactivar tu propio usuario.")

    usuario_db.enable = False
    commit_o_error(db, "baja de usuario")
    return {"detail": f"Usuario {usuario_db.username} desactivado."}
