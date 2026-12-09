# Akralab CRM

CRM de servicio técnico de Akralab (clientes, incidencias, órdenes de trabajo), migrado desde
`BD Akralab 2023.accdb` a **MySQL + FastAPI + NiceGUI**. Misma arquitectura que Metalorum.

| Capa | Dónde |
|---|---|
| BD MySQL | `mysql/schema.sql` |
| Migración desde Access | `mysql/migrar_access.py` |
| API (FastAPI, puerto 8089) | `api/` → `/docs` |
| Web (NiceGUI, puerto 8090) | `web/` |
| Web móvil de firma (NiceGUI, puerto 8091) | `web_movil/` |

## Puesta en marcha (local, Windows)

1. Dependencias:
   ```
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
   La migración necesita el driver ODBC **Microsoft Access Driver (\*.mdb, \*.accdb)** de 64 bits.

2. Copia `.env.example` como `.env` y rellena `DB_USER` / `DB_PASSWORD` (un usuario MySQL con permiso
   para crear la base de datos) y genera `SECRET_KEY` y `STORAGE_SECRET`:
   ```
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```

3. Crea la BD y migra los datos de Access (deja `BD Akralab 2023.accdb` en `data/`):
   ```
   python mysql/migrar_access.py --admin-pass TU_CONTRASEÑA
   ```
   **Borra y recrea las tablas**: úsalo solo para la carga inicial.

4. Arranca API y web: `run.bat` → http://127.0.0.1:8090 (usuario `admin`).

## Demo con SQLite

El motor se elige con la variable `prod` de `api/conexion.py`: `prod = True` usa MySQL (producción) y
`prod = False` usa SQLite (demo). Las adaptaciones de SQLite están en `api/sqlite_demo.py`, que solo se
carga con `prod = False`.

```
python sqlite/crear_bd_sqlite.py           # esquema + datos de prueba (los de mysql/datos_prueba.sql)
python sqlite/crear_bd_sqlite.py --vacia   # esquema + usuario admin
```

La BD se guarda en `sqlite/akralab_demo.sqlite` (o en `DB_SQLITE_PATH`). Usuario `admin` / `admin`.
Diferencias con MySQL: en las búsquedas, las mayúsculas solo se ignoran en letras sin tilde (`Á` ≠ `á`)
y las tildes sí cuentan (`camion` ≠ `camión`).

## De Access a MySQL

| Access | MySQL |
|---|---|
| `01_Cliente` | `clientes` (se conservan los Id) |
| `02_Dir_Alternativa` | `direcciones` |
| `03_Incidencias` (`Año-` + `OT`) | `incidencias` (`no_ot` = `AAAA-NNNNNN`) |
| `04_Observaciones` | `observaciones` |
| `05_OT` (`Artículo_1..4`, `Cant_1..4`) | `ordenes_trabajo` + `ot_lineas` (sin límite de artículos) |
| `Listado Tecnicos` + `NIF_Técnico` | `tecnicos` |
| `Listado_*` (texto libre en la incidencia) | Tablas de catálogo con clave foránea |

"Incidencias Pendientes" = incidencias **sin fecha de fin**, igual que la consulta de Access. Al cerrar una
incidencia hay que rellenar su fecha de fin. La marca **Estado final** de los estados solo cambia el color en el listado.
