# SentinelX — Referencia de API REST (`/api/v1`)

La API sigue convenciones RESTful sobre JSON en UTF-8 y expone especificación OpenAPI interactiva en `/docs` y `/openapi.json`.

---

## 1. Esquemas de autenticación

| Mecanismo | Encabezado HTTP | Uso |
|---|---|---|
| JWT Bearer | `Authorization: Bearer <access_token>` | Usuarios autenticados en la consola web (expiración por defecto: 30 min). |
| Clave de ingesta por fuente | `X-Ingest-Key: sx_<token>` | Conectores y agentes de telemetría hacia `POST /api/v1/ingest/{source_id}`. |
| Clave de servicio | `X-Service-Key: <SERVICE_API_KEY>` | Flujos automatizados de `n8n` hacia `/api/v1/integrations/n8n/*`. |

---

## 2. Envolturas estándar

### 2.1 Respuesta paginada (`Page<T>`)

Parámetros comunes: `page` (`>= 1`, por defecto `1`) y `page_size` (`1..200`, por defecto `20`).

```json
{
  "items": [],
  "total": 42,
  "page": 1,
  "page_size": 20,
  "pages": 3
}
```

### 2.2 Envoltura uniforme de error

Todas las respuestas `4xx` y `5xx` utilizan el mismo formato sin exponer trazas internas del servidor:

```json
{
  "error": {
    "code": "forbidden",
    "message": "No tiene permisos para realizar esta acción",
    "details": {
      "required": ["rules:write"]
    }
  }
}
```

Códigos estandarizados: `validation_error` (`422`), `unauthorized` (`401`), `forbidden` (`403`), `not_found` (`404`), `conflict` (`409`), `rate_limited` (`429`), `integration_error` (`502`), `internal_error` (`500`).

---

## 3. Catálogo de endpoints por módulo

### 3.1 Autenticación y sesiones propias (`/api/v1/auth`)

| Método | Ruta | Permiso / Acceso | Estado | Descripción |
|---|---|---|---|---|
| `POST` | `/auth/login` | Público (10 req/min/IP) | `200` | Valida credenciales, aplica política de bloqueo y emite par `access_token` + `refresh_token`. |
| `POST` | `/auth/refresh` | Público | `200` | Rota el `refresh_token`; revoca la sesión si detecta reutilización de un token anterior. |
| `POST` | `/auth/logout` | JWT | `204` | Revoca la sesión actual y registra `logout` en bitácora. |
| `GET` | `/auth/me` | JWT | `200` | Perfil del usuario autenticado con roles y permisos efectivos. |
| `PUT` | `/auth/me` | JWT | `200` | Actualiza nombre completo y correo electrónico propios. |
| `POST` | `/auth/me/password` | JWT | `204` | Cambia contraseña actual cumpliendo política de complejidad y revoca las demás sesiones. |
| `POST` | `/auth/password-reset/request` | Público | `202` | Genera token de recuperación sin revelar si el correo existe. |
| `POST` | `/auth/password-reset/confirm` | Público | `204` | Consume token válido, establece nueva contraseña y revoca sesiones. |
| `GET` | `/auth/sessions` | JWT | `200` | Lista las sesiones activas propias indicando `current`. |
| `DELETE` | `/auth/sessions/{session_id}` | JWT | `204` | Revoca una sesión activa perteneciente al usuario. |

### 3.2 Usuarios, roles, permisos y sesiones globales

| Método | Ruta | Permiso | Estado | Descripción |
|---|---|---|---|---|
| `GET` | `/users/options` | JWT | `200` | Lista compacta de usuarios activos para selectores de asignación. |
| `GET` | `/users` | `users:read` | `200` | Lista paginada con filtros `search`, `is_active`, `role`. |
| `POST` | `/users` | `users:write` | `201` | Crea un nuevo usuario y asigna sus roles iniciales. |
| `GET` | `/users/{user_id}` | `users:read` | `200` | Obtiene el detalle administrativo de un usuario. |
| `PUT` | `/users/{user_id}` | `users:write` | `200` | Actualiza correo y nombre completo. |
| `PATCH` | `/users/{user_id}/status` | `users:write` | `200` | Activa o desactiva la cuenta (impide auto-desactivación). |
| `PUT` | `/users/{user_id}/roles` | `users:write` | `200` | Reemplaza los roles asignados (impide retirarse `admin` a sí mismo). |
| `POST` | `/users/{user_id}/reset-password` | `users:write` | `204` | Restablecimiento administrativo de contraseña y cierre de sesiones. |
| `GET` | `/roles` | `roles:read` | `200` | Lista roles con sus permisos y conteo de usuarios. |
| `POST` | `/roles` | `roles:write` | `201` | Crea un rol personalizado. |
| `PUT` | `/roles/{role_id}` | `roles:write` | `200` | Actualiza nombre visible y descripción del rol. |
| `DELETE` | `/roles/{role_id}` | `roles:write` | `204` | Elimina un rol no perteneciente al sistema y sin usuarios asignados. |
| `PUT` | `/roles/{role_id}/permissions` | `roles:write` | `200` | Actualiza la matriz de permisos de un rol. |
| `GET` | `/permissions` | `roles:read` | `200` | Catálogo completo de permisos del sistema. |
| `GET` | `/admin/sessions` | `sessions:manage` | `200` | Lista global de sesiones activas de todos los usuarios. |
| `DELETE` | `/admin/sessions/{session_id}` | `sessions:manage` | `204` | Revoca administrativamente cualquier sesión activa. |

### 3.3 Fuentes de seguridad (`/api/v1/sources`)

| Método | Ruta | Permiso | Estado | Descripción |
|---|---|---|---|---|
| `GET` | `/sources` | `sources:read` | `200` | Lista paginada con conteo total y eventos de las últimas 24 h. |
| `POST` | `/sources` | `sources:write` | `201` | Registra fuente y devuelve `ingest_key` por única vez. |
| `GET` | `/sources/{source_id}` | `sources:read` | `200` | Detalle de una fuente. |
| `PUT` | `/sources/{source_id}` | `sources:write` | `200` | Actualiza metadatos, configuración no sensible y estado operativo. |
| `DELETE` | `/sources/{source_id}` | `sources:write` | `204` | Elimina la fuente (retorna `409` si ya posee eventos históricos). |
| `POST` | `/sources/{source_id}/rotate-key` | `sources:write` | `200` | Genera y muestra una nueva clave de ingesta invalidando la anterior. |
| `POST` | `/sources/{source_id}/test` | `sources:write` | `200` | Verifica estado operativo, clave y recencia de sincronización. |

### 3.4 Ingesta y eventos (`/api/v1/ingest`, `/api/v1/events`)

| Método | Ruta | Permiso / Acceso | Estado | Descripción |
|---|---|---|---|---|
| `POST` | `/ingest/{source_id}` | `X-Ingest-Key` | `200` | Ingesta de 1 a 500 eventos crudos; normaliza, deduplica y evalúa IoCs. |
| `POST` | `/events` | `events:write` | `200` | Ingesta autenticada por JWT para carga manual o pruebas. |
| `POST` | `/events/simulate` | `events:write` | `200` | **DEMO**: inyecta escenarios (`campaign`, `bruteforce_vpn`, `recon`, `lateral_movement`, `noise`) marcados con `raw._demo=true`. |
| `GET` | `/events/stats` | `events:read` | `200` | Agregaciones por tipo de fuente, severidad y tipo de evento. |
| `GET` | `/events` | `events:read` | `200` | Consulta histórica paginada con múltiples criterios de filtrado y ordenamiento. |
| `GET` | `/events/{event_id}` | `events:read` | `200` | Detalle completo con carga cruda, normalizada, correlaciones y traza (`trace`). |

### 3.5 Correlaciones, reglas e IA (`/api/v1/correlations`, `/api/v1/correlation-rules`, `/api/v1/ai`)

| Método | Ruta | Permiso | Estado | Descripción |
|---|---|---|---|---|
| `POST` | `/correlations/run` | `correlations:write` | `200` | Ejecuta bajo demanda el motor de correlación en la ventana indicada. |
| `GET` | `/correlations/runs` | `correlations:read` | `200` | Historial paginado de ejecuciones del motor. |
| `GET` | `/correlations` | `correlations:read` | `200` | Lista paginada de correlaciones detectadas. |
| `GET` | `/correlations/{correlation_id}` | `correlations:read` | `200` | Detalle con eventos vinculados, análisis IA y grafo `nodes`/`edges`. |
| `PATCH` | `/correlations/{correlation_id}` | `correlations:write` | `200` | Cambia el estado de revisión (`new`, `reviewed`, `false_positive`). |
| `POST` | `/correlations/{correlation_id}/analyze` | `ai:write` | `200` | Re-ejecuta el análisis narrativo con LangChain + Ollama. |
| `GET` | `/correlation-rules` | `rules:read` | `200` | Lista todas las reglas de correlación. |
| `POST` | `/correlation-rules` | `rules:write` | `201` | Crea una nueva regla de correlación multi-fuente. |
| `GET` | `/correlation-rules/{rule_id}` | `rules:read` | `200` | Obtiene el detalle de una regla. |
| `PUT` | `/correlation-rules/{rule_id}` | `rules:write` | `200` | Actualiza una regla existente. |
| `DELETE` | `/correlation-rules/{rule_id}` | `rules:write` | `204` | Elimina una regla. |
| `PATCH` | `/correlation-rules/{rule_id}/toggle` | `rules:write` | `200` | Habilita o deshabilita una regla. |
| `GET` | `/ai/status` | `ai:read` | `200` | Estado de conectividad con Ollama, modelos disponibles y LangFlow. |
| `GET` | `/ai/analyses` | `ai:read` | `200` | Historial paginado de análisis generados. |
| `POST` | `/ai/test` | `ai:write` | `200` | Prueba diagnóstica de generación con el modelo configurado. |

### 3.6 Alertas e incidentes (`/api/v1/alerts`, `/api/v1/incidents`)

| Método | Ruta | Permiso | Estado | Descripción |
|---|---|---|---|---|
| `GET` | `/alerts` | `alerts:read` | `200` | Lista paginada de alertas con filtros operativos. |
| `GET` | `/alerts/{alert_id}` | `alerts:read` | `200` | Detalle con correlación, eventos, análisis IA e historial. |
| `PATCH` | `/alerts/{alert_id}` | `alerts:write` | `200` | Actualiza estado, severidad, responsable y/u observación. |
| `POST` | `/alerts/{alert_id}/comments` | `alerts:write` | `201` | Registra un comentario de seguimiento. |
| `POST` | `/alerts/{alert_id}/incident` | `incidents:write` | `201` | Escala la alerta creando un incidente `INC-AAAA-NNNN` vinculado. |
| `GET` | `/incidents` | `incidents:read` | `200` | Lista paginada de incidentes. |
| `POST` | `/incidents` | `incidents:write` | `201` | Crea un incidente vinculando cero o más alertas. |
| `GET` | `/incidents/{incident_id}` | `incidents:read` | `200` | Detalle con alertas vinculadas y línea de tiempo. |
| `PATCH` | `/incidents/{incident_id}` | `incidents:write` | `200` | Actualiza incidente (`status="resolved"` exige `resolution`). |
| `POST` | `/incidents/{incident_id}/actions` | `incidents:write` | `201` | Documenta una acción de investigación, contención, erradicación o nota. |

### 3.7 Bitácora, dashboard, reportes, plataforma y n8n

| Método | Ruta | Permiso / Acceso | Estado | Descripción |
|---|---|---|---|---|
| `GET` | `/audit/logs` | `audit:read` | `200` | Consulta paginada de bitácora inmutable. |
| `GET` | `/audit/logs/filters` | `audit:read` | `200` | Módulos y acciones distintos presentes en bitácora. |
| `GET` | `/audit/verify` | `audit:read` | `200` | Verifica la integridad completa de la cadena hash SHA-256. |
| `POST` | `/audit/module-sessions/enter` | JWT | `201` | Registra el ingreso del usuario a un módulo de la UI. |
| `POST` | `/audit/module-sessions/{session_id}/exit` | JWT (propietario) | `200` | Cierra la sesión de módulo calculando `duration_seconds`. |
| `GET` | `/audit/module-sessions` | `audit:read` | `200` | Historial paginado de permanencia por módulo. |
| `GET` | `/dashboard/summary` | `dashboard:read` | `200` | KPIs, series temporales, top IPs, usuarios sospechosos y salud. |
| `GET` | `/reports/types` | `reports:read` | `200` | Catálogo de los 13 reportes operacionales y gerenciales. |
| `POST` | `/reports/generate` | `reports:generate` | `200` | Genera y descarga el archivo binario (`pdf`, `docx` o `xlsx`). |
| `GET` | `/reports/history` | `reports:read` | `200` | Historial paginado de reportes generados. |
| `GET` | `/notifications/me` | JWT | `200` | Notificaciones in-app del usuario autenticado. |
| `GET` | `/notifications/me/unread-count` | JWT | `200` | Contador de notificaciones no leídas. |
| `PATCH` | `/notifications/{notification_id}/read` | JWT | `204` | Marca una notificación como leída. |
| `POST` | `/notifications/read-all` | JWT | `204` | Marca todas las notificaciones propias como leídas. |
| `GET` | `/notifications` | `notifications:read` | `200` | Historial global de notificaciones (`in_app` y `slack`). |
| `POST` | `/notifications/test-slack` | `notifications:write` | `200` | Envía notificación de prueba a Slack (o registra simulación). |
| `GET` | `/config` | `config:read` | `200` | Lista parámetros del sistema (secretos enmascarados). |
| `PUT` | `/config/{key}` | `config:write` | `200` | Modifica y valida un parámetro en tiempo de ejecución. |
| `GET` / `POST` | `/iocs` | `iocs:read` / `iocs:write` | `200` / `201` | Consulta paginada y alta de indicadores IoC. |
| `PUT` / `DELETE` | `/iocs/{ioc_id}` | `iocs:write` | `200` / `204` | Edición y baja de indicadores IoC. |
| `GET` | `/health` | Público | `200` | Sonda de disponibilidad del backend. |
| `GET` | `/health/services` | `health:read` | `200` | Salud detallada de PostgreSQL, Ollama, n8n, Slack, LangFlow y planificador. |
| `POST` | `/integrations/n8n/correlate` | `X-Service-Key` | `200` | Ejecuta correlación, IA y alertas sobre los grupos preagrupados por n8n. |
| `POST` | `/integrations/n8n/audit` | `X-Service-Key` | `200` | Registra ejecuciones del flujo automatizado en `audit_logs`. |
| `GET` | `/integrations/n8n/heartbeat` | `X-Service-Key` | `200` | Verificación de conectividad autenticada desde n8n. |
