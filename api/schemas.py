# api/schemas.py
from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Annotated, List, Literal, Optional

from pydantic import (
    BaseModel, BeforeValidator, ConfigDict, Field, PlainSerializer,
)

# =====================================================================
# FORMATO DE FECHA GLOBAL: ÚNICO SITIO donde se define (API y web lo importan de aquí).
# Es el formato en que la API ENVÍA las fechas en el JSON, el que la web usa al enviarlas y el que
# se ve en pantalla (tablas, fichas, inputs con su máscara y calendario, y reloj del footer).
# No depende de MySQL: las columnas DATE/DATETIME llegan como date/datetime de Python y se
# formatean aquí con strftime (nunca con DATE_FORMAT en SQL).
# Al recibir, la API acepta cualquiera de los formatos posibles (parse_flex_date).
#
# Formatos posibles:
#   "YYYY-MM-DD"  -> 2026-03-15   |  2026-03-15 10:20:00   (ISO 8601, recomendado: ordena bien como texto)
#   "DD-MM-YYYY"  -> 15-03-2026   |  15-03-2026 10:20:00
#   "DD/MM/YYYY"  -> 15/03/2026   |  15/03/2026 10:20:00
# =====================================================================
date_option = 3

if date_option == 1:
    format_date_global = "YYYY-MM-DD"
elif date_option == 2:
    format_date_global = "DD-MM-YYYY"
elif date_option == 3:
    format_date_global = "DD/MM/YYYY"

_FORMATOS_FECHA = {"YYYY-MM-DD": "%Y-%m-%d", "DD-MM-YYYY": "%d-%m-%Y", "DD/MM/YYYY": "%d/%m/%Y"}
if format_date_global not in _FORMATOS_FECHA:
    raise ValueError(f"format_date_global no válido: {format_date_global!r}. Usa uno de {list(_FORMATOS_FECHA)}")
FMT_FECHA = _FORMATOS_FECHA[format_date_global]          # strftime para date
FMT_FECHA_HORA = f"{FMT_FECHA} %H:%M:%S"                  # strftime para datetime

_RE_FECHA_YMD = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T](\d{1,2}):(\d{2})(?::(\d{2}))?)?")
_RE_FECHA_DMY = re.compile(r"^(\d{1,2})[-/](\d{1,2})[-/](\d{4})(?:[ T](\d{1,2}):(\d{2})(?::(\d{2}))?)?")


# =====================================================================
# SERIALIZADORES / PARSERS DE FECHA
# =====================================================================
def format_datetime_to_str(v: Optional[datetime]) -> Optional[str]:
    return v.strftime(FMT_FECHA_HORA) if v else None


def format_date_to_str(v: Optional[date]) -> Optional[str]:
    if not v:
        return None
    return (v.date() if isinstance(v, datetime) else v).strftime(FMT_FECHA)


def parse_flex_datetime(v) -> Optional[datetime]:
    """Acepta date, datetime o texto en cualquiera de los formatos posibles (con hora opcional).
    Vacío o no válido -> None."""
    if v is None:
        return None
    if isinstance(v, datetime):
        return v
    if isinstance(v, date):
        return datetime(v.year, v.month, v.day)
    t = str(v).strip()
    if m := _RE_FECHA_YMD.match(t):
        a, mes, d, h, mi, sg = m.groups()
    elif m := _RE_FECHA_DMY.match(t):
        d, mes, a, h, mi, sg = m.groups()
    else:
        return None
    try:
        return datetime(int(a), int(mes), int(d), int(h or 0), int(mi or 0), int(sg or 0))
    except ValueError:
        return None


def parse_flex_date(v) -> Optional[date]:
    """Acepta date, datetime o texto en cualquiera de los formatos posibles. Vacío o no válido -> None."""
    dt = parse_flex_datetime(v)
    return dt.date() if dt else None


def _fecha_o_hoy(v) -> date:
    return parse_flex_date(v) or date.today()


# Tipos anotados reutilizables
FechaIn = Annotated[Optional[date], BeforeValidator(parse_flex_date)]
FechaHoyIn = Annotated[date, BeforeValidator(_fecha_o_hoy)]
FechaOut = Annotated[Optional[date], PlainSerializer(format_date_to_str, return_type=Optional[str])]
FechaHoraOut = Annotated[Optional[datetime], PlainSerializer(format_datetime_to_str, return_type=Optional[str])]




# =====================================================================
# HORAS (columnas TIME): la API envía y recibe "HH:MM"
# =====================================================================
_RE_HORA = re.compile(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?$")


def parse_hora(v) -> Optional[time]:
    """Acepta time, timedelta (así devuelve PyMySQL las columnas TIME) o texto "HH:MM[:SS]". Vacío -> None."""
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v.time()
    if isinstance(v, time):
        return v
    if isinstance(v, timedelta):
        seg = int(v.total_seconds()) % 86400
        return time(seg // 3600, (seg % 3600) // 60)
    m = _RE_HORA.match(str(v).strip())
    if not m:
        return None
    try:
        return time(int(m.group(1)), int(m.group(2)))
    except ValueError:
        return None


def format_hora(v) -> Optional[str]:
    t = parse_hora(v)
    return t.strftime("%H:%M") if t else None


HoraIn = Annotated[Optional[time], BeforeValidator(parse_hora)]
HoraOut = Annotated[Optional[time], BeforeValidator(parse_hora),
                    PlainSerializer(format_hora, return_type=Optional[str])]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# =====================================================================
# 1. USUARIOS Y AUTH
# =====================================================================
class UsuarioCreateSchema(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1)
    role: str = "empleado"
    enable: bool = True


class UsuarioUpdateSchema(BaseModel):
    username: Optional[str] = None
    password: Optional[str] = None
    role: Optional[str] = None
    enable: Optional[bool] = None


class UsuarioResponseSchema(ORMModel):
    id: int
    username: str
    role: str
    fecha_alta: FechaOut = None
    enable: bool


class TokenSchema(BaseModel):
    access_token: str
    token_type: str


# =====================================================================
# 2. CATÁLOGOS Y TÉCNICOS
# =====================================================================
class CatalogoCreateSchema(BaseModel):
    nombre: str = Field(min_length=1, max_length=128)
    orden: int = 0
    enable: bool = True
    es_final: Optional[bool] = None      # Solo estados de incidencia


class CatalogoUpdateSchema(BaseModel):
    nombre: Optional[str] = Field(default=None, min_length=1, max_length=128)
    orden: Optional[int] = None
    enable: Optional[bool] = None
    es_final: Optional[bool] = None


class CatalogoResponseSchema(ORMModel):
    id: int
    nombre: str
    orden: int
    enable: bool
    es_final: Optional[bool] = None


class TecnicoCreateSchema(BaseModel):
    nombre: str = Field(min_length=1, max_length=255)
    nif: Optional[str] = None
    id_usuario: Optional[int] = None
    enable: bool = True


class TecnicoUpdateSchema(BaseModel):
    nombre: Optional[str] = Field(default=None, min_length=1, max_length=255)
    nif: Optional[str] = None
    id_usuario: Optional[int] = None
    enable: Optional[bool] = None


class TecnicoResponseSchema(ORMModel):
    id: int
    nombre: str
    nif: Optional[str] = None
    id_usuario: Optional[int] = None
    enable: bool


# =====================================================================
# 3. CLIENTES Y DIRECCIONES
# =====================================================================
class DireccionCreateSchema(BaseModel):
    nombre: Optional[str] = None
    direccion: str = Field(min_length=1, max_length=255)
    telefono: Optional[str] = None
    email: Optional[str] = None


class DireccionUpdateSchema(BaseModel):
    nombre: Optional[str] = None
    direccion: Optional[str] = Field(default=None, min_length=1, max_length=255)
    telefono: Optional[str] = None
    email: Optional[str] = None


class DireccionResponseSchema(ORMModel):
    id: int
    id_cliente: int
    nombre: Optional[str] = None
    direccion: str
    telefono: Optional[str] = None
    email: Optional[str] = None


class ClienteCreateSchema(BaseModel):
    no_cliente: Optional[int] = None      # Vacío = siguiente número libre
    nombre: str = Field(min_length=1, max_length=128)
    contacto: Optional[str] = None
    telefono: Optional[str] = None
    email: Optional[str] = None
    observaciones: Optional[str] = None
    fecha_alta: FechaIn = None
    enable: bool = True
    direcciones: List[DireccionCreateSchema] = []


class ClienteUpdateSchema(BaseModel):
    no_cliente: Optional[int] = None
    nombre: Optional[str] = Field(default=None, min_length=1, max_length=128)
    contacto: Optional[str] = None
    telefono: Optional[str] = None
    email: Optional[str] = None
    observaciones: Optional[str] = None
    fecha_alta: FechaIn = None
    enable: Optional[bool] = None


class ClienteResumenSchema(ORMModel):
    id: int
    no_cliente: int
    nombre: str
    contacto: Optional[str] = None
    telefono: Optional[str] = None
    email: Optional[str] = None
    enable: bool


class ClienteResponseSchema(ClienteResumenSchema):
    observaciones: Optional[str] = None
    fecha_alta: FechaOut = None
    direcciones: List[DireccionResponseSchema] = []


# =====================================================================
# 4. INCIDENCIAS Y OBSERVACIONES
# =====================================================================
class IncidenciaCreateSchema(BaseModel):
    no_ot: Optional[str] = None                  # Vacío = siguiente de la serie anual (AAAA-NNNNNN)
    id_cliente: int
    fecha_inicio: FechaHoyIn = None
    id_estado_incidencia: Optional[int] = None   # Vacío = primer estado del catálogo
    id_direccion: Optional[int] = None
    fecha_fin: FechaIn = None
    hotline: bool = False
    id_tipo_equipo: Optional[int] = None
    id_marca: Optional[int] = None
    modelo: Optional[str] = None
    no_serie: Optional[str] = None
    detalle: Optional[str] = None
    equipo_sustitucion: Optional[str] = None
    te_ti: Optional[str] = Field(default=None, max_length=2)
    fi_fe: Optional[str] = Field(default=None, max_length=2)
    id_taller: Optional[int] = None
    id_tipo_incidencia: Optional[int] = None
    id_estado_equipo: Optional[int] = None


class IncidenciaUpdateSchema(BaseModel):
    no_ot: Optional[str] = None
    id_cliente: Optional[int] = None
    fecha_inicio: FechaIn = None
    id_estado_incidencia: Optional[int] = None
    id_direccion: Optional[int] = None
    fecha_fin: FechaIn = None
    hotline: Optional[bool] = None
    id_tipo_equipo: Optional[int] = None
    id_marca: Optional[int] = None
    modelo: Optional[str] = None
    no_serie: Optional[str] = None
    detalle: Optional[str] = None
    equipo_sustitucion: Optional[str] = None
    te_ti: Optional[str] = Field(default=None, max_length=2)
    fi_fe: Optional[str] = Field(default=None, max_length=2)
    id_taller: Optional[int] = None
    id_tipo_incidencia: Optional[int] = None
    id_estado_equipo: Optional[int] = None


class ObservacionCreateSchema(BaseModel):
    texto: str = Field(min_length=1)


class ObservacionResponseSchema(ORMModel):
    id: int
    id_incidencia: int
    texto: str
    fecha: FechaHoraOut = None
    username: Optional[str] = None


class IncidenciaResumenSchema(ORMModel):
    id: int
    no_ot: str
    id_cliente: int
    no_cliente: Optional[int] = None
    cliente_nombre: Optional[str] = None
    fecha_inicio: FechaOut = None
    fecha_fin: FechaOut = None
    hotline: bool
    tipo_equipo_nombre: Optional[str] = None
    marca_nombre: Optional[str] = None
    modelo: Optional[str] = None
    no_serie: Optional[str] = None
    id_estado_incidencia: int
    estado_nombre: Optional[str] = None
    estado_final: bool = False
    taller_nombre: Optional[str] = None
    tipo_incidencia_nombre: Optional[str] = None


class IncidenciaResponseSchema(IncidenciaResumenSchema):
    id_direccion: Optional[int] = None
    id_tipo_equipo: Optional[int] = None
    id_marca: Optional[int] = None
    detalle: Optional[str] = None
    equipo_sustitucion: Optional[str] = None
    te_ti: Optional[str] = None
    fi_fe: Optional[str] = None
    id_taller: Optional[int] = None
    id_tipo_incidencia: Optional[int] = None
    id_estado_equipo: Optional[int] = None
    estado_equipo_nombre: Optional[str] = None
    username: Optional[str] = None
    created_at: FechaHoraOut = None
    updated_at: FechaHoraOut = None
    observaciones: List[ObservacionResponseSchema] = []


# =====================================================================
# 5. ÓRDENES DE TRABAJO
# =====================================================================
# Firma manuscrita: data URL PNG generado por el canvas del formulario (límite ~1,5 MB)
FirmaIn = Annotated[Optional[str], Field(max_length=2_000_000,
                        pattern=r"^data:image/png;base64,[A-Za-z0-9+/=]+$")]


class OtLineaSchema(BaseModel):
    articulo: str = Field(min_length=1, max_length=255)
    cantidad: Decimal = Field(default=Decimal("1"), ge=0)
    precio: Decimal = Field(default=Decimal("0"), ge=0)
    orden: int = 0


class OtLineaResponseSchema(ORMModel):
    id: int
    orden: int
    articulo: str
    cantidad: float
    precio: float = 0
    total: float = 0


class OrdenTrabajoCreateSchema(BaseModel):
    id_tecnico: Optional[int] = None
    fecha: FechaHoyIn = None
    hora_inicio: HoraIn = None
    hora_fin: HoraIn = None
    descripcion_incidencia: Optional[str] = None
    descripcion_asistencia: Optional[str] = None
    horas_trabajo: Decimal = Decimal("0")
    tiempo_desplazamiento: HoraIn = None
    km_desplazamiento: int = 0
    firma_conforme: Optional[str] = None
    firma_cliente: FirmaIn = None
    lineas: List[OtLineaSchema] = []


class OrdenTrabajoUpdateSchema(BaseModel):
    id_tecnico: Optional[int] = None
    fecha: FechaIn = None
    hora_inicio: HoraIn = None
    hora_fin: HoraIn = None
    descripcion_incidencia: Optional[str] = None
    descripcion_asistencia: Optional[str] = None
    horas_trabajo: Optional[Decimal] = None
    tiempo_desplazamiento: HoraIn = None
    km_desplazamiento: Optional[int] = None
    firma_conforme: Optional[str] = None
    firma_cliente: FirmaIn = None                  # None (enviado) borra la firma
    lineas: Optional[List[OtLineaSchema]] = None   # Si se envía, sustituye todas las líneas


class OrdenTrabajoResponseSchema(ORMModel):
    id: int
    id_incidencia: int
    id_tecnico: Optional[int] = None
    tecnico_nombre: Optional[str] = None
    tecnico_nif: Optional[str] = None
    fecha: FechaOut = None
    hora_inicio: HoraOut = None
    hora_fin: HoraOut = None
    descripcion_incidencia: Optional[str] = None
    descripcion_asistencia: Optional[str] = None
    horas_trabajo: float = 0
    tiempo_desplazamiento: HoraOut = None
    km_desplazamiento: int = 0
    firma_conforme: Optional[str] = None
    firma_cliente: Optional[str] = None
    lineas: List[OtLineaResponseSchema] = []


# =====================================================================
# 6. DASHBOARD
# =====================================================================
# Dimensiones por las que se puede agrupar un gráfico (la API las traduce a columnas, nunca a SQL libre)
DimensionDashboard = Literal["estado", "tipo_incidencia", "taller", "tipo_equipo", "marca", "estado_equipo",
                             "cliente", "te_ti", "fi_fe", "hotline", "periodo"]
TipoGrafico = Literal["barras", "pastel", "lineas"]


class GraficoPersonalizadoSchema(BaseModel):
    id: str = Field(min_length=1, max_length=40)
    titulo: str = Field(min_length=1, max_length=80)
    dimension: DimensionDashboard = "estado"
    tipo: TipoGrafico = "barras"
    estados: List[int] = []                 # Vacío = todos los estados
    limite: int = Field(default=8, ge=3, le=20)


class DashboardConfigSchema(BaseModel):
    """Preferencias del dashboard de un usuario. Los valores por defecto son los de un usuario nuevo."""
    periodo: Literal["anio", "mes", "rango"] = "anio"
    kpis_ocultos: List[str] = []            # "total" o "estado:<id>"
    estados_graficos: List[int] = []        # Vacío = todos los estados
    tipo_distribucion: Literal["pastel", "barras"] = "pastel"
    ver_evolucion: bool = True
    ver_distribucion: bool = True
    evolucion_apilada: bool = True
    personalizados: List[GraficoPersonalizadoSchema] = Field(default=[], max_length=12)
