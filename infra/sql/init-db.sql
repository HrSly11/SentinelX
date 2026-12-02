-- =============================================================================
-- SentinelX — Inicialización de bases de datos PostgreSQL (plantilla)
-- En entornos manuales ajuste la contraseña antes de ejecutar como superusuario.
-- En Docker Compose la base principal se crea mediante POSTGRES_DB y este
-- script garantiza la existencia de la base dedicada a pruebas automatizadas.
-- =============================================================================

DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'sentinelx') THEN
        CREATE ROLE sentinelx WITH LOGIN PASSWORD 'CHANGE_ME_DB_PASSWORD';
    END IF;
END
$$;

SELECT 'CREATE DATABASE sentinelx OWNER sentinelx ENCODING ''UTF8'''
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'sentinelx')\gexec

SELECT 'CREATE DATABASE sentinelx_test OWNER sentinelx ENCODING ''UTF8'''
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'sentinelx_test')\gexec

ALTER DATABASE sentinelx SET timezone TO 'UTC';
ALTER DATABASE sentinelx_test SET timezone TO 'UTC';
