# api/sqlite_demo.py
# Adaptaciones para la versión demo con SQLite.
# Solo se importa desde api/conexion.py con prod = False: con MySQL (prod = True) este módulo
# no se carga y no altera nada (ni modelos, ni consultas, ni routers).
import os
import sys
import warnings
from pathlib import Path

from sqlalchemy import event
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.engine import Engine
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.sql import functions

# En el .exe (PyInstaller) la raíz es la carpeta del ejecutable, no la carpeta temporal de extracción
RAIZ = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent

# Ruta del fichero SQLite (DB_SQLITE_PATH en el .env; si es relativa, se toma desde la raíz del proyecto)
SQLITE_PATH = Path(os.getenv("DB_SQLITE_PATH", "sqlite/akralab_demo.sqlite"))
if not SQLITE_PATH.is_absolute():
    SQLITE_PATH = RAIZ / SQLITE_PATH
SQLITE_URL = f"sqlite:///{SQLITE_PATH.as_posix()}"

# SQLite no tiene DECIMAL nativo: SQLAlchemy lo convierte a Decimal igualmente y avisa en cada arranque
warnings.filterwarnings("ignore", message=r".*does \*not\* support Decimal objects natively.*")


# =====================================================================
# EQUIVALENCIAS DE FUNCIONES Y TIPOS MySQL -> SQLite
# =====================================================================
@compiles(functions.now, "sqlite")
def _now_sqlite(element, compiler, **kw):
    # MySQL NOW() devuelve la hora local; CURRENT_TIMESTAMP de SQLite sería UTC
    return "datetime('now', 'localtime')"


@compiles(functions.current_date, "sqlite")
def _current_date_sqlite(element, compiler, **kw):
    return "date('now', 'localtime')"


@compiles(MEDIUMTEXT, "sqlite")
def _mediumtext_sqlite(type_, compiler, **kw):
    # Firma manuscrita (data URL): en SQLite TEXT no tiene límite práctico
    return "TEXT"


def _anio(valor):
    """YEAR() de MySQL sobre fechas ISO (AAAA-MM-DD) guardadas como texto."""
    return int(str(valor)[:4]) if valor else None


def _mes(valor):
    """MONTH() de MySQL sobre fechas ISO (AAAA-MM-DD) guardadas como texto."""
    return int(str(valor)[5:7]) if valor else None


def configurar_engine(engine: Engine) -> None:
    """Ajustes por conexión: claves foráneas activas, WAL para lecturas concurrentes y YEAR/MONTH."""

    @event.listens_for(engine, "connect")
    def _al_conectar(dbapi_conn, _registro):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys = ON")    # Sin esto SQLite ignora ON DELETE CASCADE / SET NULL / RESTRICT
        cur.execute("PRAGMA journal_mode = WAL")   # API, web y web móvil leen a la vez sin bloquearse
        cur.close()
        dbapi_conn.create_function("year", 1, _anio, deterministic=True)
        dbapi_conn.create_function("month", 1, _mes, deterministic=True)
