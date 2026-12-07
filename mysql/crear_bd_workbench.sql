-- =====================================================================
-- AKRALAB CRM - Instalación completa para MySQL Workbench
-- Crea la BD, todas las tablas (copia de mysql/schema.sql) y el usuario admin/admin.
-- ATENCIÓN: borra las tablas si ya existen.
-- =====================================================================
CREATE DATABASE IF NOT EXISTS akralab_db
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_0900_ai_ci;
USE akralab_db;

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

DROP TABLE IF EXISTS dashboard_config;
DROP TABLE IF EXISTS ot_lineas;
DROP TABLE IF EXISTS ordenes_trabajo;
DROP TABLE IF EXISTS observaciones;
DROP TABLE IF EXISTS incidencias;
DROP TABLE IF EXISTS direcciones;
DROP TABLE IF EXISTS clientes;
DROP TABLE IF EXISTS tecnicos;
DROP TABLE IF EXISTS marcas;
DROP TABLE IF EXISTS tipos_equipo;
DROP TABLE IF EXISTS estados_equipo;
DROP TABLE IF EXISTS estados_incidencia;
DROP TABLE IF EXISTS talleres;
DROP TABLE IF EXISTS tipos_incidencia;
DROP TABLE IF EXISTS usuarios;

SET FOREIGN_KEY_CHECKS = 1;

-- ---------------------------------------------------------------------
-- USUARIOS (login de la aplicación)
-- ---------------------------------------------------------------------
CREATE TABLE usuarios (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    username      VARCHAR(100) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role          VARCHAR(50)  NOT NULL DEFAULT 'empleado',
    fecha_alta    DATE         NOT NULL DEFAULT (CURRENT_DATE),
    enable        BOOLEAN      NOT NULL DEFAULT TRUE,
    UNIQUE KEY uq_usuarios_username (username)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- Preferencias del dashboard por usuario (KPI visibles, gráficos, gráficos personalizados) en JSON
CREATE TABLE dashboard_config (
    id_usuario INT      NOT NULL PRIMARY KEY,
    config     JSON     NOT NULL,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_dashboard_config_usuario FOREIGN KEY (id_usuario) REFERENCES usuarios (id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- ---------------------------------------------------------------------
-- CATÁLOGOS (antes tablas Listado_* de Access)
-- Misma estructura en todos: nombre único, orden de presentación y baja lógica.
-- ---------------------------------------------------------------------
CREATE TABLE marcas (
    id     INT AUTO_INCREMENT PRIMARY KEY,
    nombre VARCHAR(128) NOT NULL,
    orden  INT          NOT NULL DEFAULT 0,
    enable BOOLEAN      NOT NULL DEFAULT TRUE,
    UNIQUE KEY uq_marcas_nombre (nombre)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE tipos_equipo LIKE marcas;
ALTER TABLE tipos_equipo RENAME INDEX uq_marcas_nombre TO uq_tipos_equipo_nombre;
CREATE TABLE estados_equipo LIKE marcas;
ALTER TABLE estados_equipo RENAME INDEX uq_marcas_nombre TO uq_estados_equipo_nombre;
CREATE TABLE estados_incidencia LIKE marcas;
ALTER TABLE estados_incidencia RENAME INDEX uq_marcas_nombre TO uq_estados_incidencia_nombre;
-- Estado final (Finalizado...): solo para el color del estado en el listado; pendientes = fecha_fin vacía
ALTER TABLE estados_incidencia ADD COLUMN es_final BOOLEAN NOT NULL DEFAULT FALSE;
CREATE TABLE talleres LIKE marcas;
ALTER TABLE talleres RENAME INDEX uq_marcas_nombre TO uq_talleres_nombre;
CREATE TABLE tipos_incidencia LIKE marcas;
ALTER TABLE tipos_incidencia RENAME INDEX uq_marcas_nombre TO uq_tipos_incidencia_nombre;

-- ---------------------------------------------------------------------
-- TÉCNICOS (antes "Listado Tecnicos" + NIF que se repetía en cada OT)
-- ---------------------------------------------------------------------
CREATE TABLE tecnicos (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    nombre     VARCHAR(255) NOT NULL,
    nif        VARCHAR(20)  NULL,
    id_usuario INT          NULL,
    enable     BOOLEAN      NOT NULL DEFAULT TRUE,
    UNIQUE KEY uq_tecnicos_nombre (nombre),
    KEY ix_tecnicos_usuario (id_usuario),
    CONSTRAINT fk_tecnicos_usuario FOREIGN KEY (id_usuario) REFERENCES usuarios (id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- ---------------------------------------------------------------------
-- CLIENTES Y DIRECCIONES ALTERNATIVAS
-- ---------------------------------------------------------------------
CREATE TABLE clientes (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    no_cliente    INT          NOT NULL,
    nombre        VARCHAR(128) NOT NULL,
    contacto      VARCHAR(128) NULL,
    telefono      VARCHAR(30)  NULL,
    email         VARCHAR(150) NULL,
    observaciones TEXT         NULL,
    fecha_alta    DATE         NOT NULL DEFAULT (CURRENT_DATE),
    enable        BOOLEAN      NOT NULL DEFAULT TRUE,
    UNIQUE KEY uq_clientes_no_cliente (no_cliente),
    KEY ix_clientes_nombre (nombre)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE direcciones (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    id_cliente INT          NOT NULL,
    nombre     VARCHAR(128) NULL,
    direccion  VARCHAR(255) NOT NULL,
    telefono   VARCHAR(30)  NULL,
    email      VARCHAR(150) NULL,
    KEY ix_direcciones_cliente (id_cliente),
    CONSTRAINT fk_direcciones_cliente FOREIGN KEY (id_cliente) REFERENCES clientes (id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- ---------------------------------------------------------------------
-- INCIDENCIAS
-- no_ot: serie anual "AAAA-NNNNNN" (antes campos "Año-" + "OT")
-- te_ti / fi_fe: códigos de 2 letras heredados de Access, se mantienen tal cual
-- ---------------------------------------------------------------------
CREATE TABLE incidencias (
    id                    INT AUTO_INCREMENT PRIMARY KEY,
    no_ot                 VARCHAR(20)  NOT NULL,
    id_cliente            INT          NOT NULL,
    id_direccion          INT          NULL,
    fecha_inicio          DATE         NOT NULL,
    fecha_fin             DATE         NULL,
    hotline               BOOLEAN      NOT NULL DEFAULT FALSE,
    id_tipo_equipo        INT          NULL,
    id_marca              INT          NULL,
    modelo                VARCHAR(100) NULL,
    no_serie              VARCHAR(100) NULL,
    detalle               TEXT         NULL,
    equipo_sustitucion    VARCHAR(255) NULL,
    te_ti                 CHAR(2)      NULL,
    fi_fe                 CHAR(2)      NULL,
    id_estado_incidencia  INT          NOT NULL,
    id_taller             INT          NULL,
    id_tipo_incidencia    INT          NULL,
    id_estado_equipo      INT          NULL,
    id_usuario            INT          NULL,
    created_at            DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at            DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_incidencias_no_ot (no_ot),
    KEY ix_incidencias_cliente (id_cliente),
    KEY ix_incidencias_estado (id_estado_incidencia),
    KEY ix_incidencias_fecha (fecha_inicio),
    KEY ix_incidencias_no_serie (no_serie),
    CONSTRAINT fk_inc_cliente FOREIGN KEY (id_cliente) REFERENCES clientes (id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_inc_direccion FOREIGN KEY (id_direccion) REFERENCES direcciones (id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_inc_tipo_equipo FOREIGN KEY (id_tipo_equipo) REFERENCES tipos_equipo (id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_inc_marca FOREIGN KEY (id_marca) REFERENCES marcas (id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_inc_estado FOREIGN KEY (id_estado_incidencia) REFERENCES estados_incidencia (id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_inc_taller FOREIGN KEY (id_taller) REFERENCES talleres (id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_inc_tipo_incidencia FOREIGN KEY (id_tipo_incidencia) REFERENCES tipos_incidencia (id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_inc_estado_equipo FOREIGN KEY (id_estado_equipo) REFERENCES estados_equipo (id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_inc_usuario FOREIGN KEY (id_usuario) REFERENCES usuarios (id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE observaciones (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    id_incidencia INT      NOT NULL,
    texto         TEXT     NOT NULL,
    fecha         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    id_usuario    INT      NULL,
    KEY ix_obs_incidencia (id_incidencia),
    CONSTRAINT fk_obs_incidencia FOREIGN KEY (id_incidencia) REFERENCES incidencias (id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_obs_usuario FOREIGN KEY (id_usuario) REFERENCES usuarios (id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- ---------------------------------------------------------------------
-- ÓRDENES DE TRABAJO (parte de asistencia) Y SUS ARTÍCULOS
-- Los campos Artículo_1..4 / Cant_1..4 de Access pasan a ot_lineas (sin límite de 4).
-- ---------------------------------------------------------------------
CREATE TABLE ordenes_trabajo (
    id                     INT AUTO_INCREMENT PRIMARY KEY,
    id_incidencia          INT           NOT NULL,
    id_tecnico             INT           NULL,
    fecha                  DATE          NOT NULL,
    hora_inicio            TIME          NULL,
    hora_fin               TIME          NULL,
    descripcion_incidencia TEXT          NULL,
    descripcion_asistencia TEXT          NULL,
    horas_trabajo          DECIMAL(6, 2) NOT NULL DEFAULT 0,
    tiempo_desplazamiento  TIME          NULL,
    km_desplazamiento      INT           NOT NULL DEFAULT 0,
    firma_conforme         VARCHAR(255)  NULL,
    firma_cliente          MEDIUMTEXT    NULL COMMENT 'Data URL PNG de la firma manuscrita del cliente',
    created_at             DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at             DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    KEY ix_ot_incidencia (id_incidencia),
    KEY ix_ot_tecnico (id_tecnico),
    KEY ix_ot_fecha (fecha),
    CONSTRAINT fk_ot_incidencia FOREIGN KEY (id_incidencia) REFERENCES incidencias (id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_ot_tecnico FOREIGN KEY (id_tecnico) REFERENCES tecnicos (id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE ot_lineas (
    id       INT AUTO_INCREMENT PRIMARY KEY,
    id_ot    INT           NOT NULL,
    orden    INT           NOT NULL DEFAULT 0,
    articulo VARCHAR(255)  NOT NULL,
    cantidad DECIMAL(10, 2) NOT NULL DEFAULT 1,
    precio   DECIMAL(10, 2) NOT NULL DEFAULT 0,
    KEY ix_ot_lineas_ot (id_ot),
    CONSTRAINT fk_ot_lineas_ot FOREIGN KEY (id_ot) REFERENCES ordenes_trabajo (id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- ---------------------------------------------------------------------
-- USUARIO INICIAL: admin / admin (hash bcrypt, cámbialo tras el primer acceso)
-- ---------------------------------------------------------------------
INSERT INTO usuarios (username, password_hash, role, enable)
VALUES ('admin', '$2b$12$jV4G8QPjuFJNadNg2y1be.ktceMn3q/xo704Ar.1BAc4HnCCdZgh2', 'admin', TRUE) AS nuevo
ON DUPLICATE KEY UPDATE
    password_hash = nuevo.password_hash,
    role          = 'admin',
    enable        = TRUE;
