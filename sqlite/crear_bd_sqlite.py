# sqlite/crear_bd_sqlite.py
"""Crea (o regenera) la base de datos SQLite de la demo a partir de los modelos de api/models.py.

Uso (desde la raíz del proyecto, con prod = False en api/conexion.py):
    python sqlite/crear_bd_sqlite.py            -> esquema + datos de prueba (igual que mysql/datos_prueba.sql)
    python sqlite/crear_bd_sqlite.py --vacia    -> esquema + usuario admin

ATENCIÓN: borra todas las tablas y las vuelve a crear.
Contraseña de TODOS los usuarios de prueba: admin
"""
import argparse
import sys
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import String  # noqa: E402
from sqlalchemy.dialects.mysql import MEDIUMTEXT  # noqa: E402

from api.conexion import Base, engine  # noqa: E402
from api import models as m  # noqa: E402

N_CLIENTES = 250
N_INCIDENCIAS = 3000
HASH_ADMIN = "$2b$12$jV4G8QPjuFJNadNg2y1be.ktceMn3q/xo704Ar.1BAc4HnCCdZgh2"  # bcrypt de "admin"


def elt(i: int, *opciones):
    """ELT() de MySQL: elemento i (empezando en 1)."""
    return opciones[i - 1]


def hora(segundos: int) -> time:
    return (datetime.min + timedelta(seconds=segundos)).time()


# =====================================================================
# ESQUEMA
# =====================================================================
def crear_esquema() -> None:
    # Comparaciones de texto sin distinguir mayúsculas, como la colación utf8mb4_0900_ai_ci de MySQL
    # (solo afecta al DDL de este fichero SQLite; los modelos no cambian)
    for tabla in Base.metadata.tables.values():
        for col in tabla.columns:
            if isinstance(col.type, String) and not isinstance(col.type, MEDIUMTEXT) and not col.type.collation:
                col.type.collation = "NOCASE"
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


# =====================================================================
# DATOS DE PRUEBA (traducción de mysql/datos_prueba.sql, deterministas)
# =====================================================================
def datos_usuarios(hoy: date, solo_admin: bool) -> list[dict]:
    filas = [
        (1, "admin", "admin", 1500, True), (2, "lmartin", "admin", 1400, True), (3, "cruiz", "admin", 900, True),
        (4, "jgarcia", "tecnico", 1450, True), (5, "mlopez", "tecnico", 1300, True),
        (6, "asanchez", "tecnico", 1200, True), (7, "dfernandez", "tecnico", 1100, True),
        (8, "pgomez", "tecnico", 800, True), (9, "rdiaz", "tecnico", 600, True),
        (10, "smoreno", "tecnico", 300, True), (11, "ejimenez", "tecnico", 1350, False),
    ]
    if solo_admin:
        filas = filas[:1]
    return [{"id": i, "username": u, "password_hash": HASH_ADMIN, "role": r,
             "fecha_alta": hoy - timedelta(days=d), "enable": e} for i, u, r, d, e in filas]


def catalogo(nombres: list[str], finales: tuple = ()) -> list[dict]:
    filas = [{"id": i, "nombre": n, "orden": i, "enable": True} for i, n in enumerate(nombres, start=1)]
    if finales:
        for f in filas:
            f["es_final"] = f["id"] in finales
    return filas


def datos_tecnicos() -> list[dict]:
    filas = [
        (1, "Javier García Ruiz", "12345678Z", 4, True), (2, "María López Torres", "23456789D", 5, True),
        (3, "Alberto Sánchez Gil", "34567890V", 6, True), (4, "David Fernández Molina", "45678901G", 7, True),
        (5, "Paula Gómez Serrano", "56789012B", 8, True), (6, "Raúl Díaz Ortega", "67890123B", 9, True),
        (7, "Sara Moreno Castillo", "78901234X", 10, True), (8, "Enrique Jiménez Pardo", "89012345E", 11, False),
        (9, "Servicios Técnicos Levante", "B12345678", None, True),
    ]
    return [{"id": i, "nombre": n, "nif": nif, "id_usuario": u, "enable": e} for i, n, nif, u, e in filas]


ACTIVIDADES = ["Talleres", "Construcciones", "Distribuciones", "Asesoría", "Clínica", "Farmacia", "Hotel",
               "Restaurante", "Transportes", "Inmobiliaria", "Gestoría", "Academia", "Óptica", "Ferretería",
               "Electricidad", "Panadería", "Seguros", "Consultoría", "Logística", "Imprenta"]
ACTIVIDADES_ASCII = ["talleres", "construcciones", "distribuciones", "asesoria", "clinica", "farmacia", "hotel",
                     "restaurante", "transportes", "inmobiliaria", "gestoria", "academia", "optica", "ferreteria",
                     "electricidad", "panaderia", "seguros", "consultoria", "logistica", "imprenta"]
ZONAS = ["Navarro", "Montes", "Del Valle", "Ribera", "Castillo", "Moreno", "Iberia", "Levante", "Norte", "Sierra",
         "Costa", "Puerto", "Vega", "Romero", "Ortega"]
ZONAS_ASCII = ["navarro", "montes", "delvalle", "ribera", "castillo", "moreno", "iberia", "levante", "norte",
               "sierra", "costa", "puerto", "vega", "romero", "ortega"]
FORMAS = ["S.L.", "S.A.", "S.L.U.", "S.C.", "Hermanos S.L."]
NOMBRES = ["Antonio", "Carmen", "José", "Isabel", "Francisco", "Lucía", "Manuel", "Marta", "Pedro", "Elena", "Luis",
           "Cristina", "Miguel", "Rosa", "Ángel", "Pilar", "Jorge", "Teresa", "Fernando", "Nuria"]
APELLIDOS = ["García", "Rodríguez", "González", "Fernández", "López", "Martínez", "Sánchez", "Pérez", "Gómez",
             "Martín", "Jiménez", "Ruiz", "Hernández", "Díaz", "Moreno", "Muñoz", "Álvarez", "Romero", "Alonso",
             "Gutiérrez"]
OBS_CLIENTE = {0: "Cliente con contrato de mantenimiento anual.", 3: "Pago a 30 días. Enviar factura por email.",
               7: "Horario de atención: de 8:00 a 15:00."}


def datos_clientes(hoy: date) -> list[dict]:
    filas = []
    for n in range(1, N_CLIENTES + 1):
        filas.append({
            "id": n,
            "no_cliente": 1000 + n,
            "nombre": f"{ACTIVIDADES[n % 20]} {ZONAS[(n // 20) % 15]} {FORMAS[n % 5]}",
            "contacto": f"{NOMBRES[(n * 7) % 20]} {APELLIDOS[(n * 11) % 20]}",
            "telefono": f"{elt(1 + n % 2, '9', '6')}{(n * 7919) % 100000000:08d}",
            "email": f"info@{ACTIVIDADES_ASCII[n % 20]}{ZONAS_ASCII[(n // 20) % 15]}.es",
            "observaciones": OBS_CLIENTE.get(n % 10),
            "fecha_alta": hoy - timedelta(days=1100 + (n * 13) % 400),  # siempre anterior a sus incidencias
            "enable": n % 25 != 0,                                        # 1 de cada 25 dado de baja
        })
    return filas


VIAS = ["Calle", "Avenida", "Plaza", "Paseo"]
CALLES = ["Mayor", "de la Constitución", "del Mar", "de Valencia", "San Vicente", "Colón", "de la Paz",
          "Blasco Ibáñez", "del Puerto", "Real", "de Castilla", "Juan Carlos I", "de Andalucía", "Doctor Fleming",
          "de la Estación", "Sorolla", "del Carmen", "Cervantes", "de Europa", "Ramón y Cajal"]
CPS = ["46001", "46900", "03001", "12001", "28001", "08001", "41001", "29001", "30001", "50001", "46600", "03201",
       "46400", "12500", "46700"]
CIUDADES = ["Valencia", "Torrent", "Alicante", "Castellón", "Madrid", "Barcelona", "Sevilla", "Málaga", "Murcia",
            "Zaragoza", "Alzira", "Elche", "Cullera", "Vinaròs", "Gandia"]


def datos_direcciones(clientes: list[dict]) -> list[dict]:
    """Entre 2 y 5 por cliente."""
    filas = []
    for c in clientes:
        cid, dominio = c["id"], c["email"].split("@")[-1]
        for k in range(1, 2 + cid % 4 + 1):
            filas.append({
                "id": len(filas) + 1,
                "id_cliente": cid,
                "nombre": elt(k, "Sede central", "Almacén", "Delegación", "Tienda", "Oficina técnica"),
                "direccion": f"{VIAS[(cid + k) % 4]} {CALLES[(cid * 3 + k * 7) % 20]}, {1 + (cid * k * 17) % 150}"
                             f" - {CPS[(cid + k * 5) % 15]} {CIUDADES[(cid + k * 5) % 15]}",
                "telefono": f"9{(cid * 1000 + k * 137) % 100000000:08d}",
                "email": f"{elt(k, 'central', 'almacen', 'delegacion', 'tienda', 'sat')}@{dominio}",
            })
    return filas


DETALLES = ["No enciende.", "Se reinicia solo cada pocos minutos.", "Atasco de papel recurrente en la bandeja 2.",
            "Pantalla azul al arrancar Windows.", "Sin conexión a la red de la oficina.",
            "Funciona muy lento desde la última actualización.", "Ruido fuerte en el ventilador.",
            "La impresora imprime con rayas.", "No reconoce el disco duro.",
            "Error de licencia en el software de gestión.", "Configurar equipo nuevo y migrar datos del anterior.",
            "Mantenimiento preventivo programado.", "El TPV no conecta con el datáfono.", "Batería no carga.",
            "Copia de seguridad fallida en el servidor."]
MODELOS = ["Pro", "Elite", "Serie", "Office", "Max", "Lite"]


def datos_incidencias(hoy: date, direcciones: list[dict]) -> list[dict]:
    """- no_ot correlativo por año según fecha_inicio (AAAA-NNNNNN), como la API.
    - Antiguas (>45 días): casi todas Finalizado/Anulado. Recientes: estados variados.
    - fecha_fin solo en estados finales. 1 de cada 7 sin dirección alternativa."""
    dirs_cliente: dict[int, list[int]] = {}
    for d in direcciones:
        dirs_cliente.setdefault(d["id_cliente"], []).append(d["id"])

    base = []
    for n in range(1, N_INCIDENCIAS + 1):
        antig = (n * 7919) % 1000
        fecha_inicio = hoy - timedelta(days=antig)
        if antig >= 45:
            estado = 5 if n % 20 < 18 else (6 if n % 20 == 18 else 4)
        else:
            estado = 1 + n % 5
        base.append((fecha_inicio, n, estado))
    base.sort(key=lambda b: (b[0], b[1]))

    filas, contador_anio = [], {}
    for fecha_inicio, n, estado in base:
        id_cliente = 1 + (n * 37) % N_CLIENTES
        dirs = dirs_cliente.get(id_cliente, [])
        contador_anio[fecha_inicio.year] = contador_anio.get(fecha_inicio.year, 0) + 1
        creada = datetime.combine(fecha_inicio, time()) + timedelta(seconds=8 * 3600 + (n * 97) % 36000)
        if estado == 6:
            estado_equipo = None
        elif estado == 5:
            estado_equipo = {0: 4, 1: 5}.get(n % 10, 1)
        else:
            estado_equipo = 2 + n % 2                                   # Averiado / En reparación
        filas.append({
            "id": len(filas) + 1,
            "no_ot": f"{fecha_inicio.year}-{contador_anio[fecha_inicio.year]:06d}",
            "id_cliente": id_cliente,
            "id_direccion": dirs[n % len(dirs)] if dirs and n % 7 != 0 else None,
            "fecha_inicio": fecha_inicio,
            "fecha_fin": min(fecha_inicio + timedelta(days=n % 15), hoy) if estado in (5, 6) else None,
            "hotline": n % 5 == 0,
            "id_tipo_equipo": 1 + (n * 3) % 10,
            "id_marca": 1 + (n * 5) % 14,
            "modelo": f"{MODELOS[n % 6]} {100 + (n * 13) % 900}",
            "no_serie": f"{chr(65 + n % 26)}{chr(65 + (n // 26) % 26)}{(n * 104729) % 100000000:08d}",
            "detalle": DETALLES[(n * 7) % 15],
            "equipo_sustitucion": f"Equipo de préstamo PR-{1 + n % 50:03d}" if n % 9 == 0 else None,
            "te_ti": elt(1 + n % 2, "TE", "TI"),
            "fi_fe": elt(1 + (n // 2) % 2, "FI", "FE"),
            "id_estado_incidencia": estado,
            "id_taller": 1 + n % 4,
            "id_tipo_incidencia": 1 + n % 6,
            "id_estado_equipo": estado_equipo,
            "id_usuario": 1 + n % 11,
            "created_at": creada,
            "updated_at": creada,
        })
    return filas


OBSERVACIONES = ["Cliente avisado por teléfono.", "Se solicita presupuesto al proveedor.",
                 "Pendiente de recibir la pieza.", "Pieza recibida, se programa la visita.",
                 "El cliente no está disponible hasta la semana que viene.", "Se deja equipo de sustitución.",
                 "Se recoge el equipo para revisarlo en taller.", "Revisado en taller: placa base dañada.",
                 "Se reinstala el sistema operativo.", "Cliente confirma que funciona correctamente.",
                 "Se envía informe técnico por email.", "Equipo en garantía, se tramita con el fabricante."]


def datos_observaciones(hoy: date, incidencias: list[dict]) -> list[dict]:
    """De 0 a 3 por incidencia."""
    filas = []
    for i in incidencias:
        iid = i["id"]
        for k in range(1, iid % 4 + 1):
            dia = min(i["fecha_inicio"] + timedelta(days=(k - 1) * 2), hoy)
            filas.append({
                "id": len(filas) + 1,
                "id_incidencia": iid,
                "texto": OBSERVACIONES[(iid + k * 3) % 12],
                "fecha": datetime.combine(dia, time()) + timedelta(seconds=9 * 3600 + (iid * k * 331) % 32400),
                "id_usuario": 1 + (iid + k) % 11,
            })
    return filas


ASISTENCIAS = ["Diagnóstico y sustitución de la fuente de alimentación.", "Limpieza interna y cambio de pasta térmica.",
               "Reinstalación de drivers y actualización del firmware.", "Configuración de red y prueba de conectividad.",
               "Sustitución del disco duro por SSD y clonado de datos.",
               "Revisión general; se cambia el rodillo de arrastre.",
               "Restauración de la copia de seguridad y verificación.", "Instalación y configuración del equipo nuevo.",
               "Actualización de licencias del software de gestión.",
               "Revisión sin avería aparente; se deja en observación."]


def datos_ordenes(hoy: date, incidencias: list[dict], clientes: list[dict]) -> list[dict]:
    """1 o 2 por incidencia en curso, en espera o finalizada."""
    contacto = {c["id"]: c["contacto"] for c in clientes}
    base = []
    for i in incidencias:
        iid = i["id"]
        if i["id_estado_incidencia"] not in (2, 3, 4, 5):
            continue
        for k in range(1, 1 + iid % 2 + 1):
            semilla = iid * 31 + k * 17
            fecha = min(i["fecha_inicio"] + timedelta(days=(k - 1) * 3 + iid % 3), i["fecha_fin"] or hoy)
            seg_inicio = (8 + (iid + k) % 8) * 3600 + ((iid * k) % 4) * 900
            minutos = 30 + ((iid * 7 + k * 13) % 16) * 15            # de 30 min a 4 h 15 min
            seg_fin = seg_inicio + minutos * 60
            seg_desplaz = ((iid + k) % 5) * 900                       # de 0 a 60 min
            fin = datetime.combine(fecha, time()) + timedelta(seconds=seg_fin)
            base.append({
                "id_incidencia": iid,
                "id_tecnico": 9 if (iid + k) % 15 == 0 else 1 + (iid + k) % 7,
                "fecha": fecha,
                "hora_inicio": hora(seg_inicio),
                "hora_fin": hora(seg_fin),
                "descripcion_incidencia": i["detalle"],
                "descripcion_asistencia": ASISTENCIAS[(iid + k) % 10],
                "horas_trabajo": round(Decimal(minutos) / 60, 2),
                "tiempo_desplazamiento": hora(seg_desplaz),
                "km_desplazamiento": 5 + semilla % 60 if seg_desplaz > 0 else 0,
                "firma_conforme": contacto[i["id_cliente"]] if i["id_estado_incidencia"] == 5 else None,
                "created_at": fin,
                "updated_at": fin,
            })
    base.sort(key=lambda o: (o["fecha"], o["id_incidencia"]))
    for n, o in enumerate(base, start=1):
        o["id"] = n
    return base


ARTICULOS = ["Disco SSD 500 GB", "Memoria RAM 8 GB DDR4", "Fuente de alimentación 500 W", "Cable de red Cat6 (m)",
             "Tóner negro", "Kit de mantenimiento impresora", "Teclado USB", "Ratón inalámbrico", "Batería portátil",
             "Cargador portátil 65 W", "Ventilador CPU", "Pasta térmica", "Licencia antivirus 1 año",
             "Switch 8 puertos", "Rodillo de arrastre"]


def datos_lineas(ordenes: list[dict]) -> list[dict]:
    """De 0 a 3 por orden de trabajo."""
    filas = []
    for o in ordenes:
        oid = o["id"]
        for k in range(1, oid % 4 + 1):
            filas.append({"id_ot": oid, "orden": k, "articulo": ARTICULOS[(oid * 3 + k * 5) % 15],
                          "cantidad": Decimal(1 + (oid + k) % 3), "precio": Decimal("0.00")})
    return filas


# =====================================================================
# EJECUCIÓN
# =====================================================================
def main() -> int:
    parser = argparse.ArgumentParser(description="Crea la BD SQLite de la demo de Akralab CRM.")
    parser.add_argument("--vacia", action="store_true", help="solo esquema + usuario admin (sin datos de prueba)")
    args = parser.parse_args()

    if engine.dialect.name != "sqlite":
        print("api/conexion.py tiene prod = True (MySQL). No se toca la base de datos.")
        return 1

    print(f"Base de datos: {engine.url.database}")
    Path(engine.url.database).parent.mkdir(parents=True, exist_ok=True)
    crear_esquema()

    hoy = date.today()
    tablas: list[tuple] = [(m.UsuarioModel, datos_usuarios(hoy, solo_admin=args.vacia))]
    if not args.vacia:
        clientes = datos_clientes(hoy)
        direcciones = datos_direcciones(clientes)
        incidencias = datos_incidencias(hoy, direcciones)
        ordenes = datos_ordenes(hoy, incidencias, clientes)
        tablas += [
            (m.MarcaModel, catalogo(["HP", "Dell", "Lenovo", "Brother", "Epson", "Canon", "Kyocera", "Ricoh",
                                     "Samsung", "Apple", "Asus", "Acer", "Xerox", "Konica Minolta"])),
            (m.TipoEquipoModel, catalogo(["Portátil", "Sobremesa", "Impresora", "Multifunción", "Servidor",
                                          "Monitor", "Router", "Switch", "TPV", "Tablet"])),
            (m.EstadoEquipoModel, catalogo(["Operativo", "Averiado", "En reparación", "Irreparable",
                                            "Sustituido"])),
            (m.EstadoIncidenciaModel, catalogo(["Pendiente", "En curso", "Esperando material",
                                                "Esperando cliente", "Finalizado", "Anulado"], finales=(5, 6))),
            (m.TallerModel, catalogo(["Taller central", "Taller Norte", "Servicio externo",
                                      "SAT del fabricante"])),
            (m.TipoIncidenciaModel, catalogo(["Hardware", "Software", "Red / comunicaciones",
                                              "Mantenimiento preventivo", "Instalación", "Garantía"])),
            (m.TecnicoModel, datos_tecnicos()),
            (m.ClienteModel, clientes),
            (m.DireccionModel, direcciones),
            (m.IncidenciaModel, incidencias),
            (m.ObservacionModel, datos_observaciones(hoy, incidencias)),
            (m.OrdenTrabajoModel, ordenes),
            (m.OtLineaModel, datos_lineas(ordenes)),
        ]

    # Una sola transacción: o se carga todo o nada
    with engine.begin() as conn:
        for modelo, filas in tablas:
            if filas:
                conn.execute(modelo.__table__.insert(), filas)

    print("\nTabla                 Filas")
    for modelo, filas in tablas:
        print(f"{modelo.__tablename__:<20} {len(filas):>6}")
    print("\nBD creada. Usuario: admin / Contraseña: admin")
    return 0


if __name__ == "__main__":
    sys.exit(main())
