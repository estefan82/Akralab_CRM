# api/conexion.py
import os
import sys
from pathlib import Path

from sqlalchemy import URL, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Raíz del proyecto; compilado con PyInstaller es la carpeta del .exe (no la temporal _MEIxxxx)
RAIZ = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent

# Carga el .env de la raíz (no sobrescribe variables ya definidas en el entorno)
try:
    from dotenv import load_dotenv

    load_dotenv(RAIZ / ".env", override=False)
except ImportError:
    pass

# =====================================================================
# MOTOR DE BASE DE DATOS
#   prod = True  -> MySQL (producción)
#   prod = False -> SQLite (demo; crear/regenerar la BD con: python sqlite/crear_bd_sqlite.py)
# =====================================================================
prod = False

if prod:
    # --- MySQL (producción) ----------------------------------------------
    # URL.create escapa la contraseña (admite @, :, / ...)
    DATABASE_URL = URL.create("mysql+pymysql",
                              username=os.getenv("DB_USER", "root"),
                              password=os.getenv("DB_PASSWORD", "root"),
                              host=os.getenv("DB_HOST", "127.0.0.1"),
                              port=int(os.getenv("DB_PORT", "3306")),
                              database=os.getenv("DB_NAME", "akralab_db"),
                              query={"charset": "utf8mb4"},
                              )

    engine = create_engine(DATABASE_URL,
                           pool_pre_ping=True,  # Verifica si la conexión sigue viva antes de cada consulta
                           pool_recycle=3600,   # Renueva conexiones que lleven más de 1 hora inactivas
                           pool_size=10,
                           max_overflow=20,
                           )
else:
    # --- SQLite (demo) ---------------------------------------------------
    from api.sqlite_demo import SQLITE_URL as DATABASE_URL, configurar_engine

    engine = create_engine(DATABASE_URL,
                           # FastAPI usa varios hilos; espera si hay bloqueo
                           connect_args={"check_same_thread": False, "timeout": 30},
                           )
    configurar_engine(engine)

# =====================================================================
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# Dependencia para los endpoints: una sesión por petición
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
