# SentinelX — Modelo de datos (PostgreSQL)

El esquema relacional de SentinelX se gestiona mediante **SQLAlchemy 2.0** y migraciones versionadas con **Alembic** (`backend/alembic/versions/0001_initial.py`). Todas las marcas temporales utilizan `TIMESTAMPTZ` almacenadas en **UTC** (`-c timezone=utc`), y todas las llaves foráneas declaran explícitamente su política `ON DELETE`.

---

## 1. Diagrama Entidad-Relación

```mermaid
erDiagram
    users ||--o{ user_roles : "tiene"
    roles ||--o{ user_roles : "asignado_a"
    roles ||--o{ role_permissions : "concede"
    permissions ||--o{ role_permissions : "incluido_en"
    users ||--o{ user_sessions : "mantiene"
    users ||--o{ password_reset_tokens : "solicita"
    users ||--o{ user_module_sessions : "navega"
    users ||--o{ audit_logs : "ejecuta"
    users ||--o{ notifications : "recibe"
    users ||--o{ generated_reports : "genera"

    sources ||--o{ security_events : "emite"
    security_events ||--o{ security_events : "duplicate_of"

    correlation_rules ||--o{ event_correlations : "detecta"
    correlation_runs ||--o{ event_correlations : "produce"
    event_correlations ||--o{ correlation_events : "agrupa"
    security_events ||--o{ correlation_events : "participa_en"
    event_correlations ||--o{ ai_analysis : "analizada_por"
    event_correlations ||--o{ alerts : "origina"

    alerts ||--o{ alert_history : "registra"
    alerts ||--o{ incident_alerts : "escala_a"
    incidents ||--o{ incident_alerts : "vincula"
    incidents ||--o{ incident_history : "documenta"

    users {
        bigint id PK
        varchar username UK
        varchar email UK
        varchar full_name
        varchar password_hash
        boolean is_active
        int failed_login_attempts
        timestamptz locked_until
        timestamptz last_login_at
        timestamptz created_at
        timestamptz updated_at
    }

    roles {
        bigint id PK
        varchar name UK
        varchar display_name
        text description
        boolean is_system
        timestamptz created_at
    }

    permissions {
        bigint id PK
        varchar code UK
        varchar module
        varchar description
        timestamptz created_at
    }

    sources {
        bigint id PK
        varchar name UK
        varchar source_type
        varchar integration_type
        varchar vendor
        jsonb config
        varchar ingest_key_hash UK
        varchar ingest_key_prefix
        varchar connection_status
        varchar operational_status
        timestamptz last_sync_at
    }

    security_events {
        bigint id PK
        bigint source_id FK
        varchar event_type
        varchar category
        varchar severity
        timestamptz occurred_at
        timestamptz received_at
        inet src_ip
        inet dst_ip
        varchar username
        varchar hostname
        jsonb raw
        jsonb normalized
        varchar fingerprint
        boolean is_duplicate
        bigint duplicate_of_id FK
        boolean ioc_match
    }

    correlation_rules {
        bigint id PK
        varchar name UK
        boolean is_enabled
        varchar group_by
        int window_minutes
        int min_source_types
        text_array required_source_types
        jsonb conditions
        int min_events
        varchar base_severity
        int base_score
        int suppression_minutes
    }

    correlation_runs {
        bigint id PK
        varchar trigger
        timestamptz started_at
        timestamptz finished_at
        int events_scanned
        int groups_evaluated
        int correlations_created
        int correlations_updated
        int alerts_created
        varchar status
    }

    event_correlations {
        bigint id PK
        bigint run_id FK
        bigint rule_id FK
        varchar group_key_type
        varchar group_key_value
        timestamptz window_start
        timestamptz window_end
        text_array source_types
        int event_count
        int risk_score
        varchar severity
        varchar status
        text summary
        text narrative
    }

    ai_analysis {
        bigint id PK
        bigint correlation_id FK
        varchar provider
        varchar model
        varchar prompt_version
        varchar status
        jsonb observed_facts
        jsonb inferences
        jsonb attack_patterns
        varchar risk_classification
        jsonb recommendations
        text narrative
        int duration_ms
    }

    alerts {
        bigint id PK
        bigint correlation_id FK
        varchar title
        varchar severity
        varchar status
        int risk_score
        bigint assigned_to_id FK
        timestamptz resolved_at
    }

    incidents {
        bigint id PK
        varchar code UK
        varchar title
        varchar severity
        varchar status
        bigint assigned_to_id FK
        bigint created_by_id FK
        timestamptz opened_at
        timestamptz resolved_at
        text resolution
    }

    audit_logs {
        bigint id PK
        bigint user_id FK
        varchar username
        varchar ip_address
        varchar module
        varchar action
        varchar result
        jsonb details
        varchar prev_hash
        varchar hash
        timestamptz created_at
    }
```

---

## 2. Diccionario de tablas

### 2.1 Identidad, sesiones y control de acceso (RBAC)

| Tabla | Propósito | Restricciones e índices clave |
|---|---|---|
| `permissions` | Catálogo atómico de permisos en formato `modulo:accion` (30 permisos). | `uq_permissions_code` |
| `roles` | Agrupaciones lógicas de permisos (`admin`, `soc_analyst`, `supervisor`, `auditor` y roles personalizados). | `uq_roles_name`; `is_system=true` impide borrado |
| `role_permissions` | Tabla asociativa N:M entre `roles` y `permissions`. | PK `(role_id, permission_id)`; `ON DELETE CASCADE` |
| `users` | Cuentas de operadores, supervisores, auditores y administradores. | `uq_users_username`, `uq_users_email`, índice funcional `ix_users_lower_username` |
| `user_roles` | Asignación N:M de roles a usuarios. | PK `(user_id, role_id)`; `role_id ON DELETE RESTRICT` |
| `user_sessions` | Sesiones activas respaldadas por rotación de `jti` en cada `refresh_token`. | `uq_user_sessions_jti`, `ix_user_sessions_user_id` |
| `password_reset_tokens` | Tokens de recuperación de un solo uso almacenados únicamente como hash SHA-256. | `uq_password_reset_tokens_token_hash`, `ix_password_reset_tokens_user_id` |

### 2.2 Fuentes, ingesta y telemetría normalizada

| Tabla | Propósito | Restricciones e índices clave |
|---|---|---|
| `sources` | Registro de fuentes de monitoreo (`vpn`, `edr`, `firewall`, `active_directory`, `other`) y hash SHA-256 de su clave de ingesta. | `uq_sources_name`, `uq_sources_ingest_key_hash`, `ix_sources_source_type` |
| `security_events` | Eventos normalizados junto con su carga original (`raw` JSONB), huella de deduplicación (`fingerprint`) y marca de coincidencia IoC. | `source_id ON DELETE RESTRICT`; índices en `occurred_at`, `src_ip`, `username`, `hostname`, `event_type`, `severity`, `fingerprint` y `(source_id, occurred_at)` |
| `iocs` | Indicadores de compromiso activos (`ip`, `domain`, `hash`, `username`) evaluados durante la ingesta. | `uq_iocs_ioc_type_value` |

### 2.3 Motor de correlación e inteligencia artificial

| Tabla | Propósito | Restricciones e índices clave |
|---|---|---|
| `correlation_rules` | Reglas configurables con entidad agrupadora, fuentes mínimas/requeridas, condiciones JSONB, severidad/puntaje base y ventana de supresión. | `uq_correlation_rules_name` |
| `correlation_runs` | Historial de ejecuciones del motor (`scheduler`, `n8n`, `manual`) con métricas de eventos escaneados y alertas creadas. | `ix_correlation_runs_started_at` |
| `event_correlations` | Correlaciones multi-fuente detectadas con ventana efectiva, tipos de fuente (`TEXT[]`), puntaje de riesgo (`0–100`) y narrativa vigente. | `ix_event_correlations_created_at`, `ix_event_correlations_rule_group_window` |
| `correlation_events` | Relación N:M entre correlaciones y los eventos que las sustentan. | PK `(correlation_id, event_id)`, `ix_correlation_events_event_id` |
| `ai_analysis` | Resultados validados de LangChain + Ollama o del motor determinista de respaldo (`observed_facts`, `inferences`, `attack_patterns`, `recommendations`, `narrative`). | `ix_ai_analysis_correlation_id`; `correlation_id ON DELETE CASCADE` |

### 2.4 Gestión de alertas e incidentes

| Tabla | Propósito | Restricciones e índices clave |
|---|---|---|
| `alerts` | Alertas accionables generadas cuando la severidad alcanza `correlation.min_alert_severity`. | Índices en `correlation_id`, `status`, `severity`, `created_at` |
| `alert_history` | Trazabilidad cronológica de cambios de estado, severidad, asignación, comentarios y escalamiento a incidente. | `ix_alert_history_alert_id` |
| `incidents` | Incidentes formales con código secuencial único `INC-AAAA-NNNN` y resolución obligatoria al cerrar como `resolved`. | `uq_incidents_code`, índices en `status` y `severity` |
| `incident_alerts` | Relación N:M entre incidentes y alertas asociadas. | PK `(incident_id, alert_id)` |
| `incident_history` | Línea de tiempo y acciones estructuradas de respuesta (`investigation`, `containment`, `eradication`, `resolution`, `note`). | `ix_incident_history_incident_id` |

### 2.5 Auditoría inmutable, configuración, notificaciones y reportes

| Tabla | Propósito | Restricciones e índices clave |
|---|---|---|
| `audit_logs` | Bitácora append-only con cadena criptográfica (`prev_hash`, `hash = sha256(prev_hash + contenido_canonico)`). | Índices en `created_at`, `user_id`, `module`, `action`; trigger `trg_audit_logs_immutable` |
| `user_module_sessions` | Registro de entrada, salida y permanencia en segundos de cada usuario por módulo de la interfaz. | `ix_user_module_sessions_user_id_entered_at` |
| `notifications` | Bandeja de notificaciones `in_app` por usuario y registro de despachos `slack` (`sent`, `failed`, `simulated`). | `ix_notifications_user_id_is_read` |
| `system_configurations` | Parámetros operativos tipados en tiempo de ejecución (correlación, IA, notificaciones, seguridad). | PK `key` |
| `generated_reports` | Historial de archivos generados (`pdf`, `docx`, `xlsx`), filtros aplicados, tamaño en bytes y autor. | FK `generated_by_id ON DELETE SET NULL` |

---

## 3. Garantías de integridad en `audit_logs`

1. **Serialización transaccional:** cada escritura adquiere `pg_advisory_xact_lock(5820117001)` dentro de la transacción de PostgreSQL para garantizar una cadena estrictamente lineal sin bifurcaciones bajo concurrencia.
2. **Inmutabilidad en motor de base de datos:** el trigger `trg_audit_logs_immutable` invoca `audit_logs_block_mutation()` antes de cualquier `UPDATE` o `DELETE`, rechazando la operación con código SQLSTATE `42501` (`insufficient_privilege`).
3. **Verificación completa:** el servicio `audit.verify_chain()` recalcula el contenido canónico y valida todos los eslabones desde el hash génesis (`"0" * 64`).
