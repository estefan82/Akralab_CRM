# api/models.py
# Modelos ORM alineados con mysql/schema.sql
from sqlalchemy import (
    JSON, Boolean, Column, Date, DateTime, DECIMAL, ForeignKey, Integer, String, Text, Time,
)
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from api.conexion import Base


# =====================================================================
# USUARIOS
# =====================================================================
class UsuarioModel(Base):
    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(100), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False, default="empleado")
    fecha_alta = Column(Date, nullable=False, server_default=func.current_date())
    enable = Column(Boolean, nullable=False, default=True)


class DashboardConfigModel(Base):
    """Preferencias del dashboard de cada usuario (JSON validado con DashboardConfigSchema)."""
    __tablename__ = "dashboard_config"

    id_usuario = Column(Integer, ForeignKey("usuarios.id", ondelete="CASCADE"), primary_key=True)
    config = Column(JSON, nullable=False)
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())


# =====================================================================
# CATÁLOGOS
# =====================================================================
class CatalogoMixin:
    """Columnas comunes a las tablas de catálogo (antes Listado_* en Access)."""
    id = Column(Integer, primary_key=True, autoincrement=True)
    nombre = Column(String(128), unique=True, nullable=False)
    orden = Column(Integer, nullable=False, default=0)
    enable = Column(Boolean, nullable=False, default=True)


class MarcaModel(CatalogoMixin, Base):
    __tablename__ = "marcas"


class TipoEquipoModel(CatalogoMixin, Base):
    __tablename__ = "tipos_equipo"


class EstadoEquipoModel(CatalogoMixin, Base):
    __tablename__ = "estados_equipo"


class EstadoIncidenciaModel(CatalogoMixin, Base):
    __tablename__ = "estados_incidencia"
    es_final = Column(Boolean, nullable=False, default=False)


class TallerModel(CatalogoMixin, Base):
    __tablename__ = "talleres"


class TipoIncidenciaModel(CatalogoMixin, Base):
    __tablename__ = "tipos_incidencia"


# Clave de URL -> (modelo, etiqueta). Lo usan el router genérico de catálogos y la web.
CATALOGOS = {
    "marcas": (MarcaModel, "Marcas"),
    "tipos-equipo": (TipoEquipoModel, "Tipos de equipo"),
    "estados-equipo": (EstadoEquipoModel, "Estados de equipo"),
    "estados-incidencia": (EstadoIncidenciaModel, "Estados de incidencia"),
    "talleres": (TallerModel, "Talleres"),
    "tipos-incidencia": (TipoIncidenciaModel, "Tipos de incidencia"),
}


class TecnicoModel(Base):
    __tablename__ = "tecnicos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    nombre = Column(String(255), unique=True, nullable=False)
    nif = Column(String(20), nullable=True)
    id_usuario = Column(Integer, ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True)
    enable = Column(Boolean, nullable=False, default=True)


# =====================================================================
# CLIENTES Y DIRECCIONES
# =====================================================================
class ClienteModel(Base):
    __tablename__ = "clientes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    no_cliente = Column(Integer, unique=True, nullable=False)
    nombre = Column(String(128), nullable=False, index=True)
    contacto = Column(String(128), nullable=True)
    telefono = Column(String(30), nullable=True)
    email = Column(String(150), nullable=True)
    observaciones = Column(Text, nullable=True)
    fecha_alta = Column(Date, nullable=False, server_default=func.current_date())
    enable = Column(Boolean, nullable=False, default=True)

    direcciones = relationship("DireccionModel", back_populates="cliente", cascade="all, delete-orphan",
                               order_by="DireccionModel.id")


class DireccionModel(Base):
    __tablename__ = "direcciones"

    id = Column(Integer, primary_key=True, autoincrement=True)
    id_cliente = Column(Integer, ForeignKey("clientes.id", ondelete="CASCADE"), nullable=False, index=True)
    nombre = Column(String(128), nullable=True)
    direccion = Column(String(255), nullable=False)
    telefono = Column(String(30), nullable=True)
    email = Column(String(150), nullable=True)

    cliente = relationship("ClienteModel", back_populates="direcciones")


# =====================================================================
# INCIDENCIAS, OBSERVACIONES Y ÓRDENES DE TRABAJO
# =====================================================================
class IncidenciaModel(Base):
    __tablename__ = "incidencias"

    id = Column(Integer, primary_key=True, autoincrement=True)
    no_ot = Column(String(20), unique=True, nullable=False)
    id_cliente = Column(Integer, ForeignKey("clientes.id", ondelete="RESTRICT"), nullable=False, index=True)
    id_direccion = Column(Integer, ForeignKey("direcciones.id", ondelete="SET NULL"), nullable=True)
    fecha_inicio = Column(Date, nullable=False, index=True)
    fecha_fin = Column(Date, nullable=True)
    hotline = Column(Boolean, nullable=False, default=False)
    id_tipo_equipo = Column(Integer, ForeignKey("tipos_equipo.id", ondelete="RESTRICT"), nullable=True)
    id_marca = Column(Integer, ForeignKey("marcas.id", ondelete="RESTRICT"), nullable=True)
    modelo = Column(String(100), nullable=True)
    no_serie = Column(String(100), nullable=True, index=True)
    detalle = Column(Text, nullable=True)
    equipo_sustitucion = Column(String(255), nullable=True)
    te_ti = Column(String(2), nullable=True)
    fi_fe = Column(String(2), nullable=True)
    id_estado_incidencia = Column(Integer, ForeignKey("estados_incidencia.id", ondelete="RESTRICT"),
                                  nullable=False, index=True)
    id_taller = Column(Integer, ForeignKey("talleres.id", ondelete="RESTRICT"), nullable=True)
    id_tipo_incidencia = Column(Integer, ForeignKey("tipos_incidencia.id", ondelete="RESTRICT"), nullable=True)
    id_estado_equipo = Column(Integer, ForeignKey("estados_equipo.id", ondelete="RESTRICT"), nullable=True)
    id_usuario = Column(Integer, ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())

    # lazy="joined" en relaciones N:1 pequeñas: el listado sale en una sola consulta
    cliente = relationship("ClienteModel", lazy="joined")
    tipo_equipo = relationship("TipoEquipoModel", lazy="joined")
    marca = relationship("MarcaModel", lazy="joined")
    estado_incidencia = relationship("EstadoIncidenciaModel", lazy="joined")
    taller = relationship("TallerModel", lazy="joined")
    tipo_incidencia = relationship("TipoIncidenciaModel", lazy="joined")
    estado_equipo = relationship("EstadoEquipoModel", lazy="joined")
    usuario = relationship("UsuarioModel", lazy="joined")

    observaciones = relationship("ObservacionModel", back_populates="incidencia", cascade="all, delete-orphan",
                                 order_by="ObservacionModel.fecha.desc()")
    ordenes = relationship("OrdenTrabajoModel", back_populates="incidencia", cascade="all, delete-orphan",
                           order_by="OrdenTrabajoModel.fecha")

    # Nombres planos para los schemas de respuesta
    @property
    def cliente_nombre(self):
        return self.cliente.nombre if self.cliente else None

    @property
    def no_cliente(self):
        return self.cliente.no_cliente if self.cliente else None

    @property
    def tipo_equipo_nombre(self):
        return self.tipo_equipo.nombre if self.tipo_equipo else None

    @property
    def marca_nombre(self):
        return self.marca.nombre if self.marca else None

    @property
    def estado_nombre(self):
        return self.estado_incidencia.nombre if self.estado_incidencia else None

    @property
    def estado_final(self):
        return bool(self.estado_incidencia and self.estado_incidencia.es_final)

    @property
    def taller_nombre(self):
        return self.taller.nombre if self.taller else None

    @property
    def tipo_incidencia_nombre(self):
        return self.tipo_incidencia.nombre if self.tipo_incidencia else None

    @property
    def estado_equipo_nombre(self):
        return self.estado_equipo.nombre if self.estado_equipo else None

    @property
    def username(self):
        return self.usuario.username if self.usuario else None


class ObservacionModel(Base):
    __tablename__ = "observaciones"

    id = Column(Integer, primary_key=True, autoincrement=True)
    id_incidencia = Column(Integer, ForeignKey("incidencias.id", ondelete="CASCADE"), nullable=False, index=True)
    texto = Column(Text, nullable=False)
    fecha = Column(DateTime, nullable=False, server_default=func.now())
    id_usuario = Column(Integer, ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True)

    incidencia = relationship("IncidenciaModel", back_populates="observaciones")
    usuario = relationship("UsuarioModel", lazy="joined")

    @property
    def username(self):
        return self.usuario.username if self.usuario else None


class OrdenTrabajoModel(Base):
    __tablename__ = "ordenes_trabajo"

    id = Column(Integer, primary_key=True, autoincrement=True)
    id_incidencia = Column(Integer, ForeignKey("incidencias.id", ondelete="CASCADE"), nullable=False, index=True)
    id_tecnico = Column(Integer, ForeignKey("tecnicos.id", ondelete="SET NULL"), nullable=True, index=True)
    fecha = Column(Date, nullable=False, index=True)
    hora_inicio = Column(Time, nullable=True)
    hora_fin = Column(Time, nullable=True)
    descripcion_incidencia = Column(Text, nullable=True)
    descripcion_asistencia = Column(Text, nullable=True)
    horas_trabajo = Column(DECIMAL(6, 2), nullable=False, default=0)
    tiempo_desplazamiento = Column(Time, nullable=True)
    km_desplazamiento = Column(Integer, nullable=False, default=0)
    firma_conforme = Column(String(255), nullable=True)
    firma_cliente = Column(MEDIUMTEXT, nullable=True)        # Data URL PNG de la firma manuscrita
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())

    incidencia = relationship("IncidenciaModel", back_populates="ordenes")
    tecnico = relationship("TecnicoModel", lazy="joined")
    lineas = relationship("OtLineaModel", back_populates="ot", cascade="all, delete-orphan",
                          order_by="OtLineaModel.orden", lazy="selectin")

    @property
    def tecnico_nombre(self):
        return self.tecnico.nombre if self.tecnico else None

    @property
    def tecnico_nif(self):
        return self.tecnico.nif if self.tecnico else None


class OtLineaModel(Base):
    __tablename__ = "ot_lineas"

    id = Column(Integer, primary_key=True, autoincrement=True)
    id_ot = Column(Integer, ForeignKey("ordenes_trabajo.id", ondelete="CASCADE"), nullable=False, index=True)
    orden = Column(Integer, nullable=False, default=0)
    articulo = Column(String(255), nullable=False)
    cantidad = Column(DECIMAL(10, 2), nullable=False, default=1)
    precio = Column(DECIMAL(10, 2), nullable=False, default=0)

    ot = relationship("OrdenTrabajoModel", back_populates="lineas")

    @property
    def total(self):
        # Importe calculado (no se guarda para evitar incoherencias)
        return (self.cantidad or 0) * (self.precio or 0)
