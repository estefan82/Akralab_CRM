import os
import jwt
from datetime import datetime, timedelta, timezone
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from api.conexion import get_db
from api.models import UsuarioModel

# 🔐 CONFIGURACIÓN CLAVE: en producción SECRET_KEY debe venir del .env (el fallback es solo para desarrollo)
SECRET_KEY = os.getenv("SECRET_KEY", "clave_solo_desarrollo_akralab")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "480"))  # 8 horas por defecto

# Configuramos Passlib para que use Bcrypt para encriptar las contraseñas
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def obtener_password_hash(password: str) -> str:
    """Toma una contraseña limpia (ej: 'admin123') y la devuelve encriptada."""
    return pwd_context.hash(password)


def verificar_password(plain_password: str, hashed_password: str) -> bool:
    """Compara una contraseña limpia con el hash guardado en MySQL. Retorna True o False."""
    return pwd_context.verify(plain_password, hashed_password)


def crear_access_token(data: dict) -> str:
    """Genera la 'llave digital' (Token JWT) para que el usuario navegue seguro."""
    to_encode = data.copy()

    # Calculamos el tiempo en que va a caducar el token
    tiempo_expiracion = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)

    # Añadimos la fecha de expiración al token ('exp')
    to_encode.update({"exp": tiempo_expiracion})

    # Encriptamos y firmamos el token con nuestra SECRET_KEY
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


def obtener_usuario_actual(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    """
    Actúa como un escudo. Si el token es válido, deja pasar la petición
    y devuelve los datos del usuario logueado. Si no, bloquea la petición.
    """
    exception_credenciales = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token inválido, expirado o inexistente.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        # Intentamos desencriptar el token usando nuestra clave secreta
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise exception_credenciales
    except jwt.PyJWTError:
        raise exception_credenciales

    # Buscamos al usuario en MySQL para asegurarnos de que sigue activo
    usuario = db.query(UsuarioModel).filter(UsuarioModel.username == username).first()
    if usuario is None or not usuario.enable:
        raise exception_credenciales

    return usuario