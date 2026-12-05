# api/conexion.py
import os
from pathlib import Path

from sqlalchemy import URL, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Carga el .env de la raíz (no sobrescribe variables ya definidas en el entorno)
try:
    from dotenv import load_dotenv

    load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)
except ImportError:
    pass

# URL.create escapa la contraseña (admite @, :, / ...)
DATABASE_URL = URL.create(
    "mysql+pymysql",
    username=os.getenv("DB_USER", "root"),
    password=os.getenv("DB_PASSWORD", "root"),
    host=os.getenv("DB_HOST", "127.0.0.1"),
    port=int(os.getenv("DB_PORT", "3306")),
    database=os.getenv("DB_NAME", "akralab_db"),
    query={"charset": "utf8mb4"},
)

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,  # Verifica si la conexión sigue viva antes de cada consulta
    pool_recycle=3600,   # Renueva conexiones que lleven más de 1 hora inactivas
    pool_size=10,
    max_overflow=20,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# Dependencia para los endpoints: una sesión por petición
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
