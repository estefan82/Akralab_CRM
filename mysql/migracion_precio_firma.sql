-- mysql/migracion_precio_firma.sql
-- Migración para bases de datos ya creadas: precio por línea de artículo y firma manuscrita del cliente en la OT.
-- El total de cada línea (cantidad * precio) se calcula en la API, no se almacena.
ALTER TABLE ot_lineas
    ADD COLUMN precio DECIMAL(10, 2) NOT NULL DEFAULT 0 AFTER cantidad;

ALTER TABLE ordenes_trabajo
    ADD COLUMN firma_cliente MEDIUMTEXT NULL COMMENT 'Data URL PNG de la firma manuscrita del cliente' AFTER firma_conforme;
