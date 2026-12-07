-- mysql/migracion_dashboard.sql
-- Migración para bases de datos ya creadas: preferencias del dashboard por usuario.
CREATE TABLE IF NOT EXISTS dashboard_config (
    id_usuario INT      NOT NULL PRIMARY KEY,
    config     JSON     NOT NULL,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_dashboard_config_usuario FOREIGN KEY (id_usuario) REFERENCES usuarios (id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
