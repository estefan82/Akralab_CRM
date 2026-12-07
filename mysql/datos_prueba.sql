-- =====================================================================
-- AKRALAB CRM - Datos de prueba
-- Requiere haber ejecutado antes mysql/crear_bd_workbench.sql (MySQL 8.0.19+).
-- ATENCIÓN: VACÍA todas las tablas y las vuelve a llenar.
--
-- Contraseña de TODOS los usuarios de prueba: admin
-- Fechas relativas a CURDATE(): las incidencias cubren los últimos ~1000 días.
-- Los datos son deterministas (sin RAND): dos ejecuciones dan el mismo resultado.
-- =====================================================================
USE akralab_db;
SET NAMES utf8mb4;

-- Volumen de datos (máximo 5000 para cada uno)
SET @n_clientes    = 250;
SET @n_incidencias = 3000;
SET @hash_admin    = '$2b$12$jV4G8QPjuFJNadNg2y1be.ktceMn3q/xo704Ar.1BAc4HnCCdZgh2';  -- bcrypt de "admin"

-- ---------------------------------------------------------------------
-- LIMPIEZA (TRUNCATE reinicia los AUTO_INCREMENT: los ids empiezan en 1)
-- ---------------------------------------------------------------------
SET FOREIGN_KEY_CHECKS = 0;
TRUNCATE TABLE ot_lineas;
TRUNCATE TABLE ordenes_trabajo;
TRUNCATE TABLE observaciones;
TRUNCATE TABLE incidencias;
TRUNCATE TABLE direcciones;
TRUNCATE TABLE clientes;
TRUNCATE TABLE tecnicos;
TRUNCATE TABLE marcas;
TRUNCATE TABLE tipos_equipo;
TRUNCATE TABLE estados_equipo;
TRUNCATE TABLE estados_incidencia;
TRUNCATE TABLE talleres;
TRUNCATE TABLE tipos_incidencia;
TRUNCATE TABLE usuarios;
SET FOREIGN_KEY_CHECKS = 1;

-- Tabla auxiliar de números 1..5000 para generar filas (se borra al final)
DROP TABLE IF EXISTS _seq;
CREATE TABLE _seq (n INT PRIMARY KEY) ENGINE=InnoDB;
SET SESSION cte_max_recursion_depth = 10000;
INSERT INTO _seq (n)
WITH RECURSIVE s AS (SELECT 1 AS n UNION ALL SELECT n + 1 FROM s WHERE n < 5000)
SELECT n FROM s;

-- ---------------------------------------------------------------------
-- USUARIOS: 3 admin + 8 técnicos (uno desactivado)
-- ---------------------------------------------------------------------
INSERT INTO usuarios (id, username, password_hash, role, fecha_alta, enable) VALUES
    (1,  'admin',      @hash_admin, 'admin',   CURDATE() - INTERVAL 1500 DAY, TRUE),
    (2,  'lmartin',    @hash_admin, 'admin',   CURDATE() - INTERVAL 1400 DAY, TRUE),
    (3,  'cruiz',      @hash_admin, 'admin',   CURDATE() - INTERVAL 900 DAY,  TRUE),
    (4,  'jgarcia',    @hash_admin, 'tecnico', CURDATE() - INTERVAL 1450 DAY, TRUE),
    (5,  'mlopez',     @hash_admin, 'tecnico', CURDATE() - INTERVAL 1300 DAY, TRUE),
    (6,  'asanchez',   @hash_admin, 'tecnico', CURDATE() - INTERVAL 1200 DAY, TRUE),
    (7,  'dfernandez', @hash_admin, 'tecnico', CURDATE() - INTERVAL 1100 DAY, TRUE),
    (8,  'pgomez',     @hash_admin, 'tecnico', CURDATE() - INTERVAL 800 DAY,  TRUE),
    (9,  'rdiaz',      @hash_admin, 'tecnico', CURDATE() - INTERVAL 600 DAY,  TRUE),
    (10, 'smoreno',    @hash_admin, 'tecnico', CURDATE() - INTERVAL 300 DAY,  TRUE),
    (11, 'ejimenez',   @hash_admin, 'tecnico', CURDATE() - INTERVAL 1350 DAY, FALSE);

-- ---------------------------------------------------------------------
-- CATÁLOGOS
-- ---------------------------------------------------------------------
INSERT INTO marcas (nombre, orden) VALUES
    ('HP', 1), ('Dell', 2), ('Lenovo', 3), ('Brother', 4), ('Epson', 5), ('Canon', 6), ('Kyocera', 7),
    ('Ricoh', 8), ('Samsung', 9), ('Apple', 10), ('Asus', 11), ('Acer', 12), ('Xerox', 13), ('Konica Minolta', 14);

INSERT INTO tipos_equipo (nombre, orden) VALUES
    ('Portátil', 1), ('Sobremesa', 2), ('Impresora', 3), ('Multifunción', 4), ('Servidor', 5),
    ('Monitor', 6), ('Router', 7), ('Switch', 8), ('TPV', 9), ('Tablet', 10);

-- ids fijos: se usan más abajo al generar incidencias
INSERT INTO estados_equipo (id, nombre, orden) VALUES
    (1, 'Operativo', 1), (2, 'Averiado', 2), (3, 'En reparación', 3), (4, 'Irreparable', 4), (5, 'Sustituido', 5);

INSERT INTO estados_incidencia (id, nombre, orden, es_final) VALUES
    (1, 'Pendiente', 1, FALSE), (2, 'En curso', 2, FALSE), (3, 'Esperando material', 3, FALSE),
    (4, 'Esperando cliente', 4, FALSE), (5, 'Finalizado', 5, TRUE), (6, 'Anulado', 6, TRUE);

INSERT INTO talleres (nombre, orden) VALUES
    ('Taller central', 1), ('Taller Norte', 2), ('Servicio externo', 3), ('SAT del fabricante', 4);

INSERT INTO tipos_incidencia (nombre, orden) VALUES
    ('Hardware', 1), ('Software', 2), ('Red / comunicaciones', 3), ('Mantenimiento preventivo', 4),
    ('Instalación', 5), ('Garantía', 6);

-- ---------------------------------------------------------------------
-- TÉCNICOS: 8 vinculados a usuarios + 1 externo sin usuario
-- ---------------------------------------------------------------------
INSERT INTO tecnicos (id, nombre, nif, id_usuario, enable) VALUES
    (1, 'Javier García Ruiz',        '12345678Z', 4,  TRUE),
    (2, 'María López Torres',        '23456789D', 5,  TRUE),
    (3, 'Alberto Sánchez Gil',       '34567890V', 6,  TRUE),
    (4, 'David Fernández Molina',    '45678901G', 7,  TRUE),
    (5, 'Paula Gómez Serrano',       '56789012B', 8,  TRUE),
    (6, 'Raúl Díaz Ortega',          '67890123B', 9,  TRUE),
    (7, 'Sara Moreno Castillo',      '78901234X', 10, TRUE),
    (8, 'Enrique Jiménez Pardo',     '89012345E', 11, FALSE),
    (9, 'Servicios Técnicos Levante','B12345678', NULL, TRUE);

-- ---------------------------------------------------------------------
-- CLIENTES: nombre = actividad + apellido/zona + forma jurídica (únicos hasta 300)
-- ---------------------------------------------------------------------
INSERT INTO clientes (no_cliente, nombre, contacto, telefono, email, observaciones, fecha_alta, enable)
SELECT
    1000 + s.n,
    CONCAT(
        ELT(1 + s.n % 20, 'Talleres', 'Construcciones', 'Distribuciones', 'Asesoría', 'Clínica', 'Farmacia',
            'Hotel', 'Restaurante', 'Transportes', 'Inmobiliaria', 'Gestoría', 'Academia', 'Óptica',
            'Ferretería', 'Electricidad', 'Panadería', 'Seguros', 'Consultoría', 'Logística', 'Imprenta'),
        ' ',
        ELT(1 + (s.n DIV 20) % 15, 'Navarro', 'Montes', 'Del Valle', 'Ribera', 'Castillo', 'Moreno', 'Iberia',
            'Levante', 'Norte', 'Sierra', 'Costa', 'Puerto', 'Vega', 'Romero', 'Ortega'),
        ' ',
        ELT(1 + s.n % 5, 'S.L.', 'S.A.', 'S.L.U.', 'S.C.', 'Hermanos S.L.')),
    CONCAT(
        ELT(1 + (s.n * 7) % 20, 'Antonio', 'Carmen', 'José', 'Isabel', 'Francisco', 'Lucía', 'Manuel', 'Marta',
            'Pedro', 'Elena', 'Luis', 'Cristina', 'Miguel', 'Rosa', 'Ángel', 'Pilar', 'Jorge', 'Teresa',
            'Fernando', 'Nuria'),
        ' ',
        ELT(1 + (s.n * 11) % 20, 'García', 'Rodríguez', 'González', 'Fernández', 'López', 'Martínez', 'Sánchez',
            'Pérez', 'Gómez', 'Martín', 'Jiménez', 'Ruiz', 'Hernández', 'Díaz', 'Moreno', 'Muñoz', 'Álvarez',
            'Romero', 'Alonso', 'Gutiérrez')),
    CONCAT(ELT(1 + s.n % 2, '9', '6'), LPAD((s.n * 7919) % 100000000, 8, '0')),
    -- Dominio en ASCII (sin tildes) a partir de los mismos índices que el nombre
    CONCAT('info@',
        ELT(1 + s.n % 20, 'talleres', 'construcciones', 'distribuciones', 'asesoria', 'clinica', 'farmacia',
            'hotel', 'restaurante', 'transportes', 'inmobiliaria', 'gestoria', 'academia', 'optica',
            'ferreteria', 'electricidad', 'panaderia', 'seguros', 'consultoria', 'logistica', 'imprenta'),
        ELT(1 + (s.n DIV 20) % 15, 'navarro', 'montes', 'delvalle', 'ribera', 'castillo', 'moreno', 'iberia',
            'levante', 'norte', 'sierra', 'costa', 'puerto', 'vega', 'romero', 'ortega'),
        '.es'),
    CASE s.n % 10
        WHEN 0 THEN 'Cliente con contrato de mantenimiento anual.'
        WHEN 3 THEN 'Pago a 30 días. Enviar factura por email.'
        WHEN 7 THEN 'Horario de atención: de 8:00 a 15:00.'
    END,
    CURDATE() - INTERVAL (1100 + (s.n * 13) % 400) DAY,   -- siempre anterior a sus incidencias
    s.n % 25 <> 0                                          -- 1 de cada 25 dado de baja
FROM _seq s
WHERE s.n <= @n_clientes
ORDER BY s.n;

-- ---------------------------------------------------------------------
-- DIRECCIONES: entre 2 y 5 por cliente
-- ---------------------------------------------------------------------
INSERT INTO direcciones (id_cliente, nombre, direccion, telefono, email)
SELECT
    c.id,
    ELT(k.n, 'Sede central', 'Almacén', 'Delegación', 'Tienda', 'Oficina técnica'),
    CONCAT(
        ELT(1 + (c.id + k.n) % 4, 'Calle', 'Avenida', 'Plaza', 'Paseo'), ' ',
        ELT(1 + (c.id * 3 + k.n * 7) % 20, 'Mayor', 'de la Constitución', 'del Mar', 'de Valencia', 'San Vicente',
            'Colón', 'de la Paz', 'Blasco Ibáñez', 'del Puerto', 'Real', 'de Castilla', 'Juan Carlos I',
            'de Andalucía', 'Doctor Fleming', 'de la Estación', 'Sorolla', 'del Carmen', 'Cervantes',
            'de Europa', 'Ramón y Cajal'),
        ', ', 1 + (c.id * k.n * 17) % 150, ' - ',
        ELT(1 + (c.id + k.n * 5) % 15, '46001', '46900', '03001', '12001', '28001', '08001', '41001', '29001',
            '30001', '50001', '46600', '03201', '46400', '12500', '46700'), ' ',
        ELT(1 + (c.id + k.n * 5) % 15, 'Valencia', 'Torrent', 'Alicante', 'Castellón', 'Madrid', 'Barcelona',
            'Sevilla', 'Málaga', 'Murcia', 'Zaragoza', 'Alzira', 'Elche', 'Cullera', 'Vinaròs', 'Gandia')),
    CONCAT('9', LPAD((c.id * 1000 + k.n * 137) % 100000000, 8, '0')),
    CONCAT(ELT(k.n, 'central', 'almacen', 'delegacion', 'tienda', 'sat'), '@', SUBSTRING_INDEX(c.email, '@', -1))
FROM clientes c
JOIN _seq k ON k.n <= 2 + c.id % 4
ORDER BY c.id, k.n;

-- ---------------------------------------------------------------------
-- INCIDENCIAS
-- - no_ot correlativo por año según fecha_inicio (AAAA-NNNNNN), como la API.
-- - Antiguas (>45 días): casi todas Finalizado/Anulado. Recientes: estados variados.
-- - fecha_fin solo en estados finales (pendientes = fecha_fin vacía).
-- - 1 de cada 7 sin dirección alternativa.
-- ---------------------------------------------------------------------
INSERT INTO incidencias (
    no_ot, id_cliente, id_direccion, fecha_inicio, fecha_fin, hotline, id_tipo_equipo, id_marca, modelo, no_serie,
    detalle, equipo_sustitucion, te_ti, fi_fe, id_estado_incidencia, id_taller, id_tipo_incidencia,
    id_estado_equipo, id_usuario, created_at, updated_at)
SELECT
    CONCAT(YEAR(b.fecha_inicio), '-',
           LPAD(ROW_NUMBER() OVER (PARTITION BY YEAR(b.fecha_inicio) ORDER BY b.fecha_inicio, b.n), 6, '0')),
    b.id_cliente,
    d.id,
    b.fecha_inicio,
    CASE WHEN b.estado IN (5, 6) THEN LEAST(b.fecha_inicio + INTERVAL (b.n % 15) DAY, CURDATE()) END,
    b.n % 5 = 0,
    1 + (b.n * 3) % 10,
    1 + (b.n * 5) % 14,
    CONCAT(ELT(1 + b.n % 6, 'Pro', 'Elite', 'Serie', 'Office', 'Max', 'Lite'), ' ', 100 + (b.n * 13) % 900),
    CONCAT(CHAR(65 + b.n % 26), CHAR(65 + (b.n DIV 26) % 26), LPAD((b.n * 104729) % 100000000, 8, '0')),
    ELT(1 + (b.n * 7) % 15,
        'No enciende.',
        'Se reinicia solo cada pocos minutos.',
        'Atasco de papel recurrente en la bandeja 2.',
        'Pantalla azul al arrancar Windows.',
        'Sin conexión a la red de la oficina.',
        'Funciona muy lento desde la última actualización.',
        'Ruido fuerte en el ventilador.',
        'La impresora imprime con rayas.',
        'No reconoce el disco duro.',
        'Error de licencia en el software de gestión.',
        'Configurar equipo nuevo y migrar datos del anterior.',
        'Mantenimiento preventivo programado.',
        'El TPV no conecta con el datáfono.',
        'Batería no carga.',
        'Copia de seguridad fallida en el servidor.'),
    CASE WHEN b.n % 9 = 0 THEN CONCAT('Equipo de préstamo PR-', LPAD(1 + b.n % 50, 3, '0')) END,
    ELT(1 + b.n % 2, 'TE', 'TI'),
    ELT(1 + (b.n DIV 2) % 2, 'FI', 'FE'),
    b.estado,
    1 + b.n % 4,
    1 + b.n % 6,
    CASE
        WHEN b.estado = 6 THEN NULL
        WHEN b.estado = 5 THEN CASE b.n % 10 WHEN 0 THEN 4 WHEN 1 THEN 5 ELSE 1 END
        ELSE 2 + b.n % 2                                   -- Averiado / En reparación
    END,
    1 + b.n % 11,
    b.creada,
    b.creada
FROM (
    SELECT
        b0.*,
        CASE
            WHEN b0.antig >= 45 THEN CASE WHEN b0.n % 20 < 18 THEN 5 WHEN b0.n % 20 = 18 THEN 6 ELSE 4 END
            ELSE 1 + b0.n % 5
        END AS estado,
        TIMESTAMP(b0.fecha_inicio, SEC_TO_TIME(8 * 3600 + (b0.n * 97) % 36000)) AS creada
    FROM (
        SELECT
            s.n,
            1 + (s.n * 37) % @n_clientes                     AS id_cliente,
            (s.n * 7919) % 1000                              AS antig,
            CURDATE() - INTERVAL ((s.n * 7919) % 1000) DAY   AS fecha_inicio
        FROM _seq s
        WHERE s.n <= @n_incidencias
    ) b0
) b
LEFT JOIN (
    SELECT id, id_cliente,
           ROW_NUMBER() OVER (PARTITION BY id_cliente ORDER BY id) AS rn,
           COUNT(*)     OVER (PARTITION BY id_cliente)             AS cnt
    FROM direcciones
) d ON d.id_cliente = b.id_cliente AND d.rn = 1 + b.n % d.cnt AND b.n % 7 <> 0
ORDER BY b.fecha_inicio, b.n;

-- ---------------------------------------------------------------------
-- OBSERVACIONES: de 0 a 3 por incidencia
-- ---------------------------------------------------------------------
INSERT INTO observaciones (id_incidencia, texto, fecha, id_usuario)
SELECT
    i.id,
    ELT(1 + (i.id + k.n * 3) % 12,
        'Cliente avisado por teléfono.',
        'Se solicita presupuesto al proveedor.',
        'Pendiente de recibir la pieza.',
        'Pieza recibida, se programa la visita.',
        'El cliente no está disponible hasta la semana que viene.',
        'Se deja equipo de sustitución.',
        'Se recoge el equipo para revisarlo en taller.',
        'Revisado en taller: placa base dañada.',
        'Se reinstala el sistema operativo.',
        'Cliente confirma que funciona correctamente.',
        'Se envía informe técnico por email.',
        'Equipo en garantía, se tramita con el fabricante.'),
    TIMESTAMP(LEAST(i.fecha_inicio + INTERVAL ((k.n - 1) * 2) DAY, CURDATE()),
              SEC_TO_TIME(9 * 3600 + (i.id * k.n * 331) % 32400)),
    1 + (i.id + k.n) % 11
FROM incidencias i
JOIN _seq k ON k.n <= i.id % 4
ORDER BY i.id, k.n;

-- ---------------------------------------------------------------------
-- ÓRDENES DE TRABAJO: 1 o 2 por incidencia en curso, en espera o finalizada
-- ---------------------------------------------------------------------
INSERT INTO ordenes_trabajo (
    id_incidencia, id_tecnico, fecha, hora_inicio, hora_fin, descripcion_incidencia, descripcion_asistencia,
    horas_trabajo, tiempo_desplazamiento, km_desplazamiento, firma_conforme, created_at, updated_at)
SELECT
    o.id_incidencia, o.id_tecnico, o.fecha, o.hora_inicio,
    ADDTIME(o.hora_inicio, SEC_TO_TIME(o.minutos * 60)),
    o.detalle, o.asistencia,
    ROUND(o.minutos / 60, 2),
    o.desplazamiento,
    CASE WHEN o.desplazamiento > '00:00:00' THEN 5 + o.semilla % 60 ELSE 0 END,
    o.firma,
    TIMESTAMP(o.fecha, ADDTIME(o.hora_inicio, SEC_TO_TIME(o.minutos * 60))),
    TIMESTAMP(o.fecha, ADDTIME(o.hora_inicio, SEC_TO_TIME(o.minutos * 60)))
FROM (
    SELECT
        i.id AS id_incidencia,
        i.id * 31 + k.n * 17 AS semilla,
        CASE WHEN (i.id + k.n) % 15 = 0 THEN 9 ELSE 1 + (i.id + k.n) % 7 END AS id_tecnico,
        LEAST(i.fecha_inicio + INTERVAL ((k.n - 1) * 3 + i.id % 3) DAY, COALESCE(i.fecha_fin, CURDATE())) AS fecha,
        SEC_TO_TIME((8 + (i.id + k.n) % 8) * 3600 + ((i.id * k.n) % 4) * 900) AS hora_inicio,
        30 + ((i.id * 7 + k.n * 13) % 16) * 15 AS minutos,          -- de 30 min a 4 h 15 min
        SEC_TO_TIME(((i.id + k.n) % 5) * 900) AS desplazamiento,     -- de 0 a 60 min
        i.detalle,
        ELT(1 + (i.id + k.n) % 10,
            'Diagnóstico y sustitución de la fuente de alimentación.',
            'Limpieza interna y cambio de pasta térmica.',
            'Reinstalación de drivers y actualización del firmware.',
            'Configuración de red y prueba de conectividad.',
            'Sustitución del disco duro por SSD y clonado de datos.',
            'Revisión general; se cambia el rodillo de arrastre.',
            'Restauración de la copia de seguridad y verificación.',
            'Instalación y configuración del equipo nuevo.',
            'Actualización de licencias del software de gestión.',
            'Revisión sin avería aparente; se deja en observación.') AS asistencia,
        CASE WHEN i.id_estado_incidencia = 5 THEN c.contacto END AS firma
    FROM incidencias i
    JOIN clientes c ON c.id = i.id_cliente
    JOIN _seq k ON k.n <= 1 + i.id % 2
    WHERE i.id_estado_incidencia IN (2, 3, 4, 5)
) o
ORDER BY o.fecha, o.id_incidencia;

-- ---------------------------------------------------------------------
-- LÍNEAS DE ARTÍCULOS: de 0 a 3 por orden de trabajo
-- ---------------------------------------------------------------------
INSERT INTO ot_lineas (id_ot, orden, articulo, cantidad)
SELECT
    o.id,
    k.n,
    ELT(1 + (o.id * 3 + k.n * 5) % 15,
        'Disco SSD 500 GB', 'Memoria RAM 8 GB DDR4', 'Fuente de alimentación 500 W', 'Cable de red Cat6 (m)',
        'Tóner negro', 'Kit de mantenimiento impresora', 'Teclado USB', 'Ratón inalámbrico',
        'Batería portátil', 'Cargador portátil 65 W', 'Ventilador CPU', 'Pasta térmica',
        'Licencia antivirus 1 año', 'Switch 8 puertos', 'Rodillo de arrastre'),
    1 + (o.id + k.n) % 3
FROM ordenes_trabajo o
JOIN _seq k ON k.n <= o.id % 4
ORDER BY o.id, k.n;

DROP TABLE _seq;

-- ---------------------------------------------------------------------
-- RESUMEN
-- ---------------------------------------------------------------------
SELECT 'usuarios' AS tabla, COUNT(*) AS filas FROM usuarios
UNION ALL SELECT 'tecnicos', COUNT(*) FROM tecnicos
UNION ALL SELECT 'clientes', COUNT(*) FROM clientes
UNION ALL SELECT 'direcciones', COUNT(*) FROM direcciones
UNION ALL SELECT 'incidencias', COUNT(*) FROM incidencias
UNION ALL SELECT 'incidencias pendientes', COUNT(*) FROM incidencias WHERE fecha_fin IS NULL
UNION ALL SELECT 'observaciones', COUNT(*) FROM observaciones
UNION ALL SELECT 'ordenes_trabajo', COUNT(*) FROM ordenes_trabajo
UNION ALL SELECT 'ot_lineas', COUNT(*) FROM ot_lineas;
