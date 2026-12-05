# mysql/migrar_access.py
# Crea la BD MySQL (mysql/schema.sql) y migra los datos desde "BD Akralab 2023.accdb".
#
# Uso (desde la raíz del proyecto, con el .venv activo):
#   python mysql/migrar_access.py                   -> pide confirmación, recrea las tablas y migra
#   python mysql/migrar_access.py --si                 -> sin confirmación
#   python mysql/migrar_access.py --admin-pass XXXX    -> contraseña del usuario admin (si no, se genera)
#
# ATENCIÓN: schema.sql hace DROP TABLE; se pierden los datos que hubiera en MySQL.
from __future__ import annotations

import argparse
import os
import re
import secrets
import sys
import unicodedata
from datetime import datetime, time, timedelta
from pathlib import Path

import pymysql
import pyodbc
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env", override=False)

# Estados de incidencia marcados como finales (color verde en el listado)
ESTADOS_FINALES = {"finalizado"}

# Tabla Access -> tabla MySQL de catálogo
CATALOGOS_ACCESS = {
    "Listado_Marca_Equipo": "marcas",
    "Listado_Tipología_Equipos": "tipos_equipo",
    "Listado_Estado_Equipo": "estados_equipo",
    "Listado_Estado_Incidencia": "estados_incidencia",
    "Listado_Taller": "talleres",
    "Listado_Tipo_incidencia": "tipos_incidencia",
}


# =====================================================================
# UTILIDADES
# =====================================================================
def clave(nombre: str) -> str:
    """Normaliza nombres de columna de Access: sin tildes, minúsculas, solo [a-z0-9_]."""
    s = unicodedata.normalize("NFKD", nombre).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def filas(cur, tabla: str) -> list[dict]:
    cur.execute(f"SELECT * FROM [{tabla}]")
    cols = [clave(d[0]) for d in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def txt(v, largo: int | None = None):
    if v is None:
        return None
    s = str(v).strip()
    if not s:
        return None
    return s[:largo] if largo else s


def solo_fecha(v):
    return v.date() if isinstance(v, datetime) else v


def solo_hora(v):
    """Access guarda las horas como DATETIME (1899-12-30 hh:mm)."""
    if isinstance(v, datetime):
        return v.time().replace(microsecond=0)
    if isinstance(v, time):
        return v
    if isinstance(v, timedelta):
        seg = int(v.total_seconds()) % 86400
        return time(seg // 3600, (seg % 3600) // 60)
    return None


def conectar_access() -> pyodbc.Connection:
    ruta = Path(os.getenv("ACCESS_DB_PATH", "data/BD Akralab 2023.accdb"))
    if not ruta.is_absolute():
        ruta = RAIZ / ruta
    if not ruta.exists():
        sys.exit(f"No se encuentra la BD Access: {ruta}")
    return pyodbc.connect(rf"DRIVER={{Microsoft Access Driver (*.mdb, *.accdb)}};DBQ={ruta};ReadOnly=1")


def conectar_mysql(con_bd: bool = True) -> pymysql.Connection:
    return pymysql.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "akralab_db") if con_bd else None,
        charset="utf8mb4",
        autocommit=False,
    )


def ejecutar_script(cur, ruta: Path) -> None:
    """Ejecuta un .sql sentencia a sentencia (quita comentarios de línea)."""
    sql = "\n".join(l for l in ruta.read_text(encoding="utf-8").splitlines() if not l.strip().startswith("--"))
    for sentencia in (s.strip() for s in sql.split(";")):
        if sentencia:
            cur.execute(sentencia)


# =====================================================================
# MIGRACIÓN
# =====================================================================
class Migrador:
    def __init__(self, acc: pyodbc.Connection, my: pymysql.Connection):
        self.a = acc.cursor()
        self.m = my.cursor()
        self.ids: dict[str, dict[str, int]] = {}      # tabla catálogo -> {nombre normalizado: id}
        self.avisos: list[str] = []

    # ---------- catálogos ----------
    def catalogos(self) -> None:
        for tabla_acc, tabla_my in CATALOGOS_ACCESS.items():
            self.ids[tabla_my] = {}
            for i, f in enumerate(filas(self.a, tabla_acc)):
                nombre = txt(next(iter(f.values())), 128)
                if nombre:
                    self._alta_catalogo(tabla_my, nombre, orden=(i + 1) * 10)
            print(f"  {tabla_my}: {len(self.ids[tabla_my])}")

    def _alta_catalogo(self, tabla: str, nombre: str, orden: int = 999) -> int:
        k = nombre.casefold()
        if k in self.ids[tabla]:
            return self.ids[tabla][k]
        if tabla == "estados_incidencia":
            self.m.execute("INSERT INTO estados_incidencia (nombre, orden, es_final) VALUES (%s, %s, %s)",
                           (nombre, orden, k in ESTADOS_FINALES))
        else:
            self.m.execute(f"INSERT INTO {tabla} (nombre, orden) VALUES (%s, %s)", (nombre, orden))
        self.ids[tabla][k] = self.m.lastrowid
        return self.m.lastrowid

    def id_catalogo(self, tabla: str, valor) -> int | None:
        """Id del valor en el catálogo; si no existe (texto libre en Access) se da de alta."""
        nombre = txt(valor, 128)
        if not nombre:
            return None
        if nombre.casefold() not in self.ids[tabla]:
            self.avisos.append(f"'{nombre}' no estaba en {tabla}: añadido")
        return self._alta_catalogo(tabla, nombre)

    # ---------- técnicos ----------
    def tecnicos(self) -> None:
        self.ids["tecnicos"] = {}
        for f in filas(self.a, "Listado Tecnicos"):
            self._alta_tecnico(txt(f.get("tecnico"), 255))
        # NIF: en Access se repetía en cada OT; se toma el primero no vacío de cada técnico
        for f in filas(self.a, "05_OT"):
            nombre, nif = txt(f.get("tecnico"), 255), txt(f.get("nif_tecnico"), 20)
            if nombre and nif:
                self.m.execute("UPDATE tecnicos SET nif = %s WHERE id = %s AND nif IS NULL",
                               (nif, self._alta_tecnico(nombre)))
        print(f"  tecnicos: {len(self.ids['tecnicos'])}")

    def _alta_tecnico(self, nombre: str | None) -> int | None:
        if not nombre:
            return None
        k = nombre.casefold()
        if k not in self.ids["tecnicos"]:
            self.m.execute("INSERT INTO tecnicos (nombre) VALUES (%s)", (nombre,))
            self.ids["tecnicos"][k] = self.m.lastrowid
        return self.ids["tecnicos"][k]

    # ---------- clientes y direcciones (se conservan los Id de Access) ----------
    def clientes(self) -> None:
        datos, usados = [], set()
        for f in filas(self.a, "01_Cliente"):
            no = f.get("no_cliente")
            if no is None or no in usados:
                self.avisos.append(f"Cliente Id {f['id']} sin nº o duplicado ({no}): se le asigna 9{f['id']:06d}")
                no = int(f"9{f['id']:06d}")
            usados.add(no)
            datos.append((f["id"], no, txt(f.get("nombre"), 128) or f"(sin nombre {f['id']})",
                          txt(f.get("contacto"), 128)))
        self.m.executemany("INSERT INTO clientes (id, no_cliente, nombre, contacto) VALUES (%s, %s, %s, %s)", datos)
        self.clientes_ids = {d[0] for d in datos}
        print(f"  clientes: {len(datos)}")

        dirs = []
        for f in filas(self.a, "02_Dir_Alternativa"):
            if f.get("id_cliente") not in self.clientes_ids or not txt(f.get("direccion_alternativa")):
                self.avisos.append(f"Dirección Id {f['id']} sin cliente válido o vacía: omitida")
                continue
            dirs.append((f["id"], f["id_cliente"], txt(f.get("nombre"), 128),
                         txt(f.get("direccion_alternativa"), 255), txt(f.get("tel"), 30), txt(f.get("email"), 150)))
        self.m.executemany("INSERT INTO direcciones (id, id_cliente, nombre, direccion, telefono, email) "
                           "VALUES (%s, %s, %s, %s, %s, %s)", dirs)
        print(f"  direcciones: {len(dirs)}")

    def _cliente_sin_asignar(self) -> int:
        """Cliente comodín para incidencias de Access sin cliente (id_cliente es obligatorio en MySQL)."""
        if not hasattr(self, "_id_sin_cliente"):
            self.m.execute("SELECT COALESCE(MAX(no_cliente), 0) + 1 FROM clientes")
            no = self.m.fetchone()[0]
            self.m.execute("INSERT INTO clientes (no_cliente, nombre, observaciones) VALUES (%s, %s, %s)",
                           (no, "(SIN CLIENTE ASIGNADO)", "Creado en la migración desde Access"))
            self._id_sin_cliente = self.m.lastrowid
        return self._id_sin_cliente

    # ---------- incidencias, observaciones y OT ----------
    def incidencias(self) -> None:
        self.inc_ids, n = set(), 0
        for f in filas(self.a, "03_Incidencias"):
            id_cliente = f.get("id_cliente")
            if id_cliente not in self.clientes_ids:
                self.avisos.append(f"Incidencia Id {f['id']} sin cliente válido ({id_cliente}): "
                                   f"asignada a '(SIN CLIENTE ASIGNADO)'")
                id_cliente = self._cliente_sin_asignar()

            fecha_ini = solo_fecha(f.get("fecha_inicio")) or datetime.now().date()
            no_ot = txt(f.get("ot"), 20)
            if not no_ot:
                anio = re.sub(r"\D", "", str(f.get("ano") or "")) or str(fecha_ini.year)
                no_ot = f"{anio}-{f['id']:06d}"
                self.avisos.append(f"Incidencia Id {f['id']} sin nº OT: se le asigna {no_ot}")

            id_estado = self.id_catalogo("estados_incidencia", f.get("estado_incidencia")) \
                or self.id_catalogo("estados_incidencia", "Abierto")
            self.m.execute(
                "INSERT INTO incidencias (id, no_ot, id_cliente, fecha_inicio, fecha_fin, hotline, id_tipo_equipo,"
                " id_marca, modelo, no_serie, detalle, equipo_sustitucion, te_ti, fi_fe, id_estado_incidencia,"
                " id_taller, id_tipo_incidencia, id_estado_equipo)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (f["id"], no_ot, id_cliente, fecha_ini, solo_fecha(f.get("fecha_fin")), bool(f.get("hotline")),
                 self.id_catalogo("tipos_equipo", f.get("tipo_equipo")),
                 self.id_catalogo("marcas", f.get("marca")),
                 txt(f.get("modelo"), 100), txt(f.get("no_serie"), 100), txt(f.get("detalle")),
                 txt(f.get("equipo_sustitucion"), 255), txt(f.get("te_ti"), 2), txt(f.get("fi_fe"), 2),
                 id_estado,
                 self.id_catalogo("talleres", f.get("taller")),
                 self.id_catalogo("tipos_incidencia", f.get("tipo_de_incidencia")),
                 self.id_catalogo("estados_equipo", f.get("estado_equipo"))),
            )
            self.inc_ids.add(f["id"])
            n += 1
        print(f"  incidencias: {n}")

        obs = []
        for f in filas(self.a, "04_Observaciones"):
            if f.get("id_incidencias") not in self.inc_ids or not txt(f.get("observaciones")):
                self.avisos.append(f"Observación Id {f['id']} sin incidencia válida o vacía: omitida")
                continue
            obs.append((f["id_incidencias"], txt(f.get("observaciones")), f.get("fecha") or datetime.now()))
        self.m.executemany("INSERT INTO observaciones (id_incidencia, texto, fecha) VALUES (%s, %s, %s)", obs)
        print(f"  observaciones: {len(obs)}")

        n_ot = n_lin = 0
        for f in filas(self.a, "05_OT"):
            if f.get("id_incidencia") not in self.inc_ids:
                self.avisos.append(f"OT Id {f['id']} sin incidencia válida: omitida")
                continue
            self.m.execute(
                "INSERT INTO ordenes_trabajo (id, id_incidencia, id_tecnico, fecha, hora_inicio, hora_fin,"
                " descripcion_incidencia, descripcion_asistencia, horas_trabajo, tiempo_desplazamiento,"
                " km_desplazamiento, firma_conforme) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (f["id"], f["id_incidencia"], self._alta_tecnico(txt(f.get("tecnico"), 255)),
                 solo_fecha(f.get("fecha_ot")) or datetime.now().date(),
                 solo_hora(f.get("hora_inicio")), solo_hora(f.get("hora_fin")),
                 txt(f.get("descripcion_incidencia")), txt(f.get("descripcion_asistencia")),
                 # Hora_trabajo es DOUBLE con formato hora corta = fracción de día (0,0625 -> 1,5 h)
                 round((f.get("hora_trabajo") or 0) * 24, 2), solo_hora(f.get("hora_desplazam")),
                 f.get("km_desplazam") or 0, txt(f.get("firma_conforme"), 255)),
            )
            n_ot += 1
            for i in range(1, 5):
                articulo = txt(f.get(f"articulo_{i}"), 255)
                if articulo:
                    self.m.execute("INSERT INTO ot_lineas (id_ot, orden, articulo, cantidad) VALUES (%s, %s, %s, %s)",
                                   (f["id"], i, articulo, f.get(f"cant_{i}") or 1))
                    n_lin += 1
        print(f"  ordenes_trabajo: {n_ot} (líneas: {n_lin})")

    # ---------- usuario admin ----------
    def admin(self, password: str) -> None:
        from passlib.context import CryptContext
        hash_ = CryptContext(schemes=["bcrypt"], deprecated="auto").hash(password)
        self.m.execute("INSERT INTO usuarios (username, password_hash, role) VALUES ('admin', %s, 'admin')", (hash_,))


def main() -> None:
    p = argparse.ArgumentParser(description="Crea la BD MySQL y migra los datos de Access.")
    p.add_argument("--si", action="store_true", help="No pedir confirmación")
    p.add_argument("--admin-pass", help="Contraseña del usuario admin (por defecto se genera una)")
    args = p.parse_args()

    bd = os.getenv("DB_NAME", "akralab_db")
    if not args.si:
        r = input(f"Se BORRARÁN y recrearán las tablas de '{bd}' en {os.getenv('DB_HOST', '127.0.0.1')}. "
                  f"¿Continuar? (s/N): ")
        if r.strip().lower() != "s":
            sys.exit("Cancelado.")

    acc = conectar_access()

    srv = conectar_mysql(con_bd=False)
    with srv.cursor() as c:
        c.execute(f"CREATE DATABASE IF NOT EXISTS `{bd}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
    srv.commit()
    srv.close()

    my = conectar_mysql()
    try:
        print("Creando tablas (mysql/schema.sql)...")
        ejecutar_script(my.cursor(), RAIZ / "mysql" / "schema.sql")
        my.commit()

        print("Migrando datos...")
        mig = Migrador(acc, my)
        mig.catalogos()
        mig.tecnicos()
        mig.clientes()
        mig.incidencias()
        password = args.admin_pass or secrets.token_urlsafe(9)
        mig.admin(password)
        my.commit()
    except Exception:
        my.rollback()
        raise
    finally:
        my.close()
        acc.close()

    if mig.avisos:
        print(f"\nAvisos ({len(mig.avisos)}):")
        for a in mig.avisos:
            print(f"  - {a}")
    print(f"\nMigración completada. Usuario: admin / Contraseña: {password}")
    if not args.admin_pass:
        print("Cámbiala desde Administración > Usuarios.")


if __name__ == "__main__":
    main()
