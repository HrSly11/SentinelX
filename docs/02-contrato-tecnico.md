# SentinelX — Fase 2: Contrato técnico (fuente única de verdad)

> Backend y frontend DEBEN respetar este contrato. Identificadores en inglés; textos de UI y documentación en español neutro.

## 1. Estructura del repositorio

```
SentinelX/
├── backend/                 FastAPI + SQLAlchemy 2 + Alembic
│   ├── app/
│   │   ├── main.py          create_app(), middlewares, routers, exception handlers
│   │   ├── core/            config.py (pydantic-settings), database.py, security.py, deps.py,
│   │   │                    exceptions.py, logging.py, permissions.py (catálogo RBAC)
│   │   ├── models/          un archivo por agregado
│   │   ├── schemas/         Pydantic v2 (entrada/salida)
│   │   ├── repositories/    acceso a datos reutilizable (consultas con filtros/paginación)
│   │   ├── services/        auth, users, sources, ingestion, normalizers/, dedup, correlation/,
│   │   │                    ai/ (langchain + ollama), alerts, incidents, audit, notifications/ (slack, in_app),
│   │   │                    reports/ (pdf, docx, xlsx), dashboard, health, scheduler, simulator
│   │   └── api/v1/          un router por módulo
│   ├── alembic/ + alembic.ini
│   ├── scripts/             seed.py (datos iniciales/demo), simulate_events.py, wait_for_db.py
│   ├── tests/               pytest (unit + integración PostgreSQL)
│   ├── requirements.txt, requirements-dev.txt, Dockerfile, .env.example, pytest.ini
├── frontend/                React 18 + TypeScript + Vite + Tailwind + Radix UI + Recharts
├── n8n/workflows/           sentinelx-correlation.json (importable)
├── langflow/flows/          correlation-narrative.json (importable)
├── infra/                   scripts de despliegue nativo (PowerShell) y SQL de inicialización
├── docs/                    documentación técnica y manuales
├── docker-compose.yml, .env.example, README.md
```

Puertos: backend `8000`, frontend `5173` (dev, proxy `/api` → 8000) / `8080` (nginx en Docker), PostgreSQL `5432`, n8n `5678`, Ollama `11434`, LangFlow `7860`.

## 2. Convenciones de API

- Prefijo: `/api/v1`. Swagger en `/docs`, OpenAPI en `/openapi.json`.
- Autenticación: `Authorization: Bearer <access_token>` (JWT HS256, 30 min). Refresh token opaco-JWT (7 días) con rotación y revocación (tabla `user_sessions`).
- Servicios (n8n): header `X-Service-Key: <SERVICE_API_KEY>`.
- Ingesta de fuentes: header `X-Ingest-Key: <clave de la fuente>`.
- Fechas: ISO-8601 UTC con zona (`2026-11-03T10:00:00Z`).
- Listas paginadas (query `page` ≥1, `page_size` 1..200, default 20):
  ```json
  { "items": [...], "total": 123, "page": 1, "page_size": 20, "pages": 7 }
  ```
- Errores (todos los códigos 4xx/5xx):
  ```json
  { "error": { "code": "not_found", "message": "Alerta no encontrada", "details": null } }
  ```
  Códigos: `validation_error` (422, `details` = lista de campos), `unauthorized` (401), `forbidden` (403), `not_found` (404), `conflict` (409), `rate_limited` (429), `integration_error` (502), `internal_error` (500, sin trazas).
- Objetos individuales se devuelven directamente (sin envoltura). `204` sin cuerpo para eliminaciones/logout.

## 3. Enumeraciones (valores exactos)

| Enum | Valores |
|---|---|
| `SourceType` | `vpn`, `edr`, `firewall`, `active_directory`, `other` |
| `IntegrationType` | `webhook`, `syslog`, `api_pull`, `file_import`, `simulated` |
| `ConnectionStatus` | `connected`, `disconnected`, `error`, `unknown` |
| `OperationalStatus` | `active`, `inactive`, `maintenance` |
| `Severity` | `info`, `low`, `medium`, `high`, `critical` |
| `CaseStatus` (alertas e incidentes) | `new`, `investigating`, `confirmed`, `dismissed`, `resolved` |
| `CorrelationStatus` | `new`, `reviewed`, `false_positive` |
| `GroupKeyType` | `src_ip`, `username`, `hostname` |
| `RunTrigger` | `scheduler`, `n8n`, `manual` |
| `AuditResult` | `success`, `failure`, `denied` |
| `NotificationChannel` | `in_app`, `slack`, `email` |
| `NotificationStatus` | `pending`, `sent`, `failed`, `simulated` |
| `ServiceStatus` | `up`, `down`, `degraded`, `not_configured`, `simulated` |
| `IocType` | `ip`, `domain`, `hash`, `username` |
| `IncidentActionType` | `investigation`, `containment`, `eradication`, `resolution`, `note` |

Etiquetas UI: `new`=Nueva, `investigating`=En investigación, `confirmed`=Confirmada, `dismissed`=Descartada, `resolved`=Resuelta; severidades: Informativa, Baja, Media, Alta, Crítica.

Tipos de evento normalizados (`event_type`): `auth_success`, `auth_failure`, `account_locked`, `privilege_change`, `group_membership_change`, `password_change`, `vpn_connect`, `vpn_disconnect`, `vpn_auth_failure`, `malware_detected`, `suspicious_process`, `edr_quarantine`, `connection_allowed`, `connection_blocked`, `port_scan`, `ids_alert`, `other`.

## 4. Modelo de datos (PostgreSQL)

Todas las tablas con `id` (`BIGSERIAL`/`SERIAL`) y `created_at timestamptz default now()` salvo indicación. FK con `ON DELETE` explícito.

| Tabla | Columnas principales | Índices / restricciones |
|---|---|---|
| `roles` | name (unique), display_name, description, is_system | |
| `permissions` | code (unique, `modulo:accion`), module, description | |
| `role_permissions` | role_id FK CASCADE, permission_id FK CASCADE | PK compuesta |
| `users` | username (unique), email (unique), full_name, password_hash, is_active, last_login_at, failed_login_attempts, locked_until, updated_at | idx lower(username) |
| `user_roles` | user_id FK CASCADE, role_id FK RESTRICT | PK compuesta |
| `password_reset_tokens` | user_id FK CASCADE, token_hash, expires_at, used_at | |
| `user_sessions` | user_id FK CASCADE, jti (unique), ip_address, user_agent, expires_at, revoked_at, last_seen_at | idx user_id |
| `sources` | name (unique), source_type, integration_type, description, vendor, config JSONB (no secretos), ingest_key_hash, ingest_key_prefix, connection_status, operational_status, last_sync_at, updated_at | |
| `security_events` | source_id FK RESTRICT, external_id, event_type, category, severity, occurred_at, received_at, src_ip INET, dst_ip INET, src_port, dst_port, username, hostname, country, action, outcome, message, raw JSONB, normalized JSONB, fingerprint (sha256), is_duplicate, duplicate_of_id FK self SET NULL, ioc_match bool, ingest_channel | idx occurred_at, src_ip, username, (source_id, occurred_at), fingerprint, severity |
| `correlation_rules` | name unique, description, is_enabled, group_by GroupKeyType, window_minutes, min_source_types, required_source_types TEXT[], conditions JSONB, min_events, base_severity, base_score, suppression_minutes, created_by FK users, updated_at | |
| `correlation_runs` | trigger, started_at, finished_at, window_start, window_end, events_scanned, groups_evaluated, correlations_created, correlations_updated, alerts_created, status (`running`/`success`/`failed`), error | idx started_at |
| `event_correlations` | run_id FK SET NULL, rule_id FK SET NULL, group_key_type, group_key_value, window_start, window_end, source_types TEXT[], event_count, risk_score (0–100), severity, status CorrelationStatus, summary, narrative, updated_at | idx (rule_id, group_key_value, window_end), created_at |
| `correlation_events` | correlation_id FK CASCADE, event_id FK CASCADE | PK compuesta; idx event_id |
| `ai_analysis` | correlation_id FK CASCADE, provider (`ollama`/`deterministic`), model, prompt_version, status (`success`/`fallback`/`failed`), observed_facts JSONB, inferences JSONB, attack_patterns JSONB, risk_classification, recommendations JSONB, narrative, raw_response, duration_ms, error | idx correlation_id |
| `alerts` | correlation_id FK SET NULL, title, description, severity, status CaseStatus, risk_score, assigned_to_id FK users SET NULL, resolved_at, updated_at | idx status, severity, created_at |
| `alert_history` | alert_id FK CASCADE, user_id FK SET NULL, action (`created`/`status_changed`/`assigned`/`severity_changed`/`comment`/`incident_created`), field, old_value, new_value, comment | idx alert_id |
| `incidents` | code unique (`INC-AAAA-NNNN`), title, description, severity, status CaseStatus, assigned_to_id FK, created_by_id FK, opened_at, resolved_at, resolution, updated_at | idx status, severity |
| `incident_alerts` | incident_id FK CASCADE, alert_id FK CASCADE | PK compuesta |
| `incident_history` | incident_id FK CASCADE, user_id FK SET NULL, action, action_type IncidentActionType nullable, old_value, new_value, comment | idx incident_id |
| `audit_logs` | user_id FK SET NULL, username, ip_address, user_agent, module, action, entity_type, entity_id, result AuditResult, details JSONB, prev_hash, hash | idx created_at, user_id, module, action. **Trigger que bloquea UPDATE/DELETE**; `hash = sha256(prev_hash + contenido canónico)` |
| `user_module_sessions` | user_id FK CASCADE, module, entered_at, exited_at, duration_seconds, ip_address | idx (user_id, entered_at) |
| `notifications` | user_id FK CASCADE nullable (null = todos), channel, title, message, severity, related_type, related_id, status, is_read, error, sent_at | idx (user_id, is_read) |
| `system_configurations` | key PK, value JSONB, category, description, is_secret, updated_by_id FK, updated_at | |
| `iocs` | ioc_type, value, description, severity, source, is_active, created_by_id | unique (ioc_type, value) |
| `generated_reports` | report_type, format, filters JSONB, file_name, size_bytes, generated_by_id FK | |

Claves de configuración iniciales (`system_configurations`):
`correlation.window_minutes`=15, `correlation.interval_minutes`=15, `correlation.internal_scheduler_enabled`=true, `correlation.min_alert_severity`="medium", `correlation.allowlist_ips`=[], `correlation.allowlist_users`=[], `ai.enabled`=true, `ai.model`="qwen2.5:3b", `ai.temperature`=0.1, `ai.timeout_seconds`=120, `ai.max_events_per_prompt`=40, `notifications.slack_enabled`=true, `notifications.slack_min_severity`="high", `platform.name`="SentinelX", `platform.organization`="Organización Demo", `security.max_failed_logins`=5, `security.lockout_minutes`=15.

## 5. RBAC

Permisos (`code`): `dashboard:read`, `events:read`, `events:write`, `sources:read`, `sources:write`, `correlations:read`, `correlations:write`, `rules:read`, `rules:write`, `alerts:read`, `alerts:write`, `incidents:read`, `incidents:write`, `ai:read`, `ai:write`, `reports:read`, `reports:generate`, `users:read`, `users:write`, `roles:read`, `roles:write`, `audit:read`, `config:read`, `config:write`, `iocs:read`, `iocs:write`, `notifications:read`, `notifications:write`, `health:read`, `sessions:manage`.

| Rol (`name` / display) | Permisos |
|---|---|
| `admin` / Administrador | todos |
| `soc_analyst` / Analista SOC | dashboard:read, events:*, sources:read, correlations:*, rules:read, alerts:*, incidents:*, ai:*, iocs:*, reports:read, notifications:read, health:read |
| `supervisor` / Supervisor | dashboard:read, reports:*, events:read, sources:read, correlations:read, rules:read, alerts:read, incidents:read, ai:read, iocs:read, notifications:read, health:read, users:read |
| `auditor` / Auditor | audit:read, dashboard:read, events:read, sources:read, correlations:read, rules:read, alerts:read, incidents:read, ai:read, iocs:read, reports:read, notifications:read |

Usuarios demo (creados por `scripts/seed.py`, contraseñas desde variables `SEED_*_PASSWORD`, valores por defecto solo para demostración): `admin` / `Admin#2026!`, `analista` / `Analista#2026!`, `supervisor` / `Supervisor#2026!`, `auditor` / `Auditor#2026!`.

## 6. Endpoints

Leyenda: 🔓 público · 🔑 JWT con permiso indicado · 🤖 `X-Service-Key` · 📥 `X-Ingest-Key`.

### 6.1 Auth (`/auth`)
| Método y ruta | Acceso | Cuerpo / query | Respuesta |
|---|---|---|---|
| POST `/auth/login` | 🔓 (rate limit 10/min/IP) | `{username, password}` | `TokenResponse` |
| POST `/auth/refresh` | 🔓 | `{refresh_token}` | `TokenResponse` (rota el refresh) |
| POST `/auth/logout` | 🔑 | `{refresh_token?}` | 204 (revoca sesión, audita `logout`) |
| GET `/auth/me` | 🔑 | | `UserMe` |
| PUT `/auth/me` | 🔑 | `{full_name, email}` | `UserMe` |
| POST `/auth/me/password` | 🔑 | `{current_password, new_password}` | 204 |
| POST `/auth/password-reset/request` | 🔓 | `{email}` | 202 `{message}` (siempre igual, no revela existencia) |
| POST `/auth/password-reset/confirm` | 🔓 | `{token, new_password}` | 204 |
| GET `/auth/sessions` | 🔑 | | `UserSession[]` (propias, activas; `current: bool`) |
| DELETE `/auth/sessions/{id}` | 🔑 | | 204 |

Política de contraseñas: ≥10 caracteres, mayúscula, minúscula, dígito y símbolo.

```ts
TokenResponse = { access_token: string; refresh_token: string; token_type: "bearer"; expires_in: number; user: UserMe }
UserMe = { id: number; username: string; email: string; full_name: string; is_active: boolean;
           roles: string[]; permissions: string[]; last_login_at: string | null; created_at: string }
UserSession = { id: number; ip_address: string|null; user_agent: string|null; created_at: string;
                last_seen_at: string|null; expires_at: string; current: boolean }
```

### 6.2 Usuarios, roles y permisos
| Método y ruta | Permiso | Notas |
|---|---|---|
| GET `/users?search&is_active&role&page&page_size` | users:read | `Page<User>` |
| POST `/users` | users:write | `{username, email, full_name, password, role_ids[], is_active}` |
| GET `/users/{id}` · PUT `/users/{id}` | users:read · users:write | PUT `{email, full_name}` |
| PATCH `/users/{id}/status` | users:write | `{is_active}` (no puede desactivarse a sí mismo) |
| PUT `/users/{id}/roles` | users:write | `{role_ids[]}` |
| POST `/users/{id}/reset-password` | users:write | `{new_password}` |
| GET `/users/options` | 🔑 cualquiera | `[{id, username, full_name}]` activos (para asignar responsables) |
| GET `/roles` · POST `/roles` | roles:read · roles:write | Role con `permissions: Permission[]`, `user_count` |
| PUT `/roles/{id}` · DELETE `/roles/{id}` | roles:write | no se eliminan roles `is_system` ni con usuarios |
| PUT `/roles/{id}/permissions` | roles:write | `{permission_ids[]}` |
| GET `/permissions` | roles:read | `Permission[]` = `{id, code, module, description}` |

```ts
User = { id; username; email; full_name; is_active; roles: {id:number; name:string; display_name:string}[];
         last_login_at; created_at; updated_at }
Role = { id; name; display_name; description; is_system; permissions: Permission[]; user_count: number }
```

### 6.3 Fuentes (`/sources`)
| Método y ruta | Permiso | Notas |
|---|---|---|
| GET `/sources?source_type&operational_status&search` | sources:read | `Page<Source>` |
| POST `/sources` | sources:write | `{name, source_type, integration_type, vendor?, description?, config?, operational_status?}` → `SourceWithKey` (clave visible una sola vez) |
| GET `/sources/{id}` · PUT · DELETE | sources:read · sources:write | DELETE falla 409 si tiene eventos |
| POST `/sources/{id}/rotate-key` | sources:write | `SourceWithKey` |
| POST `/sources/{id}/test` | sources:write | `{status: ConnectionStatus, message, checked_at}` (verifica operatividad y recencia de eventos) |

```ts
Source = { id; name; source_type; integration_type; vendor; description; config: Record<string,unknown>;
           ingest_key_prefix: string|null; connection_status; operational_status; last_sync_at: string|null;
           events_count: number; events_last_24h: number; created_at; updated_at }
SourceWithKey = Source & { ingest_key: string }
```

### 6.4 Ingesta y eventos
| Método y ruta | Acceso | Notas |
|---|---|---|
| POST `/ingest/{source_id}` | 📥 | cuerpo: evento crudo (objeto) o `{events: [...]}` (máx 500). → `{accepted, duplicates, rejected, event_ids[], errors[]}` |
| POST `/events` | events:write | `{source_id, events:[raw...]}` misma respuesta |
| POST `/events/simulate` | events:write | `{scenario: "campaign"|"bruteforce_vpn"|"recon"|"lateral_movement"|"noise", minutes_ago?: number}` **DEMO**: genera eventos crudos marcados `raw._demo=true` y los pasa por la ingesta normal |
| GET `/events?source_id&source_type&event_type&severity&src_ip&username&hostname&date_from&date_to&is_duplicate&correlated&search&sort(occurred_at|-occurred_at|severity)&page&page_size` | events:read | `Page<SecurityEvent>` |
| GET `/events/{id}` | events:read | `SecurityEventDetail` |
| GET `/events/stats?date_from&date_to` | events:read | `{by_source_type:[{key,count}], by_severity:[...], by_event_type:[...]}` |

```ts
SecurityEvent = { id; source_id; source_name; source_type; external_id|null; event_type; category; severity;
  occurred_at; received_at; src_ip|null; dst_ip|null; src_port|null; dst_port|null; username|null; hostname|null;
  country|null; action|null; outcome|null; message; is_duplicate; duplicate_of_id|null; ioc_match; correlated: boolean }
SecurityEventDetail = SecurityEvent & { raw: object; normalized: object; fingerprint: string; ingest_channel: string;
  correlations: {id; severity; risk_score; group_key_type; group_key_value; created_at}[];
  trace: {stage: "received"|"normalized"|"deduplicated"|"stored"|"correlated"|"alerted"; at: string; detail: string}[] }
```

Formatos crudos aceptados por normalizador (cualquier campo extra se conserva en `raw`):
- **vpn**: `{timestamp, user, client_ip, assigned_ip?, country?, action: "connect"|"disconnect"|"auth_failed", gateway?, device?}`
- **edr**: `{timestamp, hostname, user?, local_ip?, detection: "malware"|"suspicious_process"|"quarantine", threat_name?, process?, severity?}`
- **firewall**: `{timestamp, src_ip, dst_ip, src_port?, dst_port?, protocol?, action: "allow"|"deny"|"drop", rule?, signature?}`; `signature` contiene "scan" → `port_scan`; IDS → `ids_alert`.
- **active_directory**: `{timestamp, event_id (4624|4625|4740|4728|4732|4672|4723|4724), target_user, source_ip?, workstation?, domain?}` → 4624 auth_success, 4625 auth_failure, 4740 account_locked, 4728/4732 group_membership_change, 4672 privilege_change, 4723/4724 password_change.
- Genérico: si llegan claves ya normalizadas (`event_type`, `src_ip`, `username`, ...) se aceptan tal cual.

Normalización de `username`: minúsculas, sin dominio (`CORP\\jperez` y `jperez@corp.local` → `jperez`). Huella `fingerprint` = sha256(source_id, event_type, occurred_at redondeado al segundo, src_ip, dst_ip, username, hostname, external_id). Duplicado = misma huella existente en las últimas 24 h → se guarda con `is_duplicate=true` y se excluye de la correlación.

### 6.5 Correlación
| Método y ruta | Permiso | Notas |
|---|---|---|
| GET `/correlations?severity&status&rule_id&group_key_type&search&date_from&date_to&page&page_size` | correlations:read | `Page<Correlation>` |
| GET `/correlations/{id}` | correlations:read | `CorrelationDetail` |
| PATCH `/correlations/{id}` | correlations:write | `{status}` |
| POST `/correlations/run` | correlations:write | `{window_minutes?}` → `CorrelationRun` (trigger `manual`) |
| GET `/correlations/runs?page&page_size` | correlations:read | `Page<CorrelationRun>` |
| POST `/correlations/{id}/analyze` | ai:write | re-ejecuta IA → `AiAnalysis` |
| GET `/correlation-rules` · POST | rules:read · rules:write | |
| GET/PUT/DELETE `/correlation-rules/{id}` · PATCH `/correlation-rules/{id}/toggle` | rules:read · rules:write | |

```ts
Correlation = { id; rule_id|null; rule_name|null; group_key_type; group_key_value; window_start; window_end;
  source_types: string[]; event_count; risk_score; severity; status; summary; created_at; updated_at;
  alert_id: number|null; has_ai_analysis: boolean }
CorrelationDetail = Correlation & { narrative|null; events: SecurityEvent[]; ai_analysis: AiAnalysis|null;
  graph: { nodes: {id:string; type:"entity"|"event"|"source"; label:string; severity?:string; source_type?:string}[];
           edges: {id:string; source:string; target:string; label?:string}[] } }
CorrelationRule = { id; name; description; is_enabled; group_by; window_minutes; min_source_types;
  required_source_types: string[]; conditions: { source_type: string; event_types: string[]; min_count: number }[];
  min_events; base_severity; base_score; suppression_minutes; created_at; updated_at }
CorrelationRun = { id; trigger; started_at; finished_at|null; window_start; window_end; events_scanned;
  groups_evaluated; correlations_created; correlations_updated; alerts_created; status; error|null }
```

**Algoritmo** (`services/correlation/engine.py`, reutilizado por scheduler, endpoint manual y n8n):
1. Extrae eventos no duplicados con `occurred_at ∈ [now − window, now]`.
2. Agrupa por `src_ip` y por `username` (y `hostname` si una regla lo pide); excluye allowlists.
3. Para cada grupo y regla activa con ese `group_by`: exige `≥ min_source_types` tipos de fuente distintos, que estén todos los `required_source_types`, que cada condición tenga `≥ min_count` eventos de sus `event_types`, y `≥ min_events` total. **Un grupo de una sola fuente nunca genera correlación** (salvo regla con `min_source_types=1`, que no existe por defecto).
4. `risk_score = min(100, base_score + Σ peso_severidad_máx_por_fuente + 5·(tipos_fuente−2) + 15 si ioc_match)`, donde la sumatoria toma el peso de la mayor severidad observada por cada `source_type` distinto para evitar que un alto volumen de ruido de una sola fuente infle el riesgo; pesos: info 0, low 2, medium 5, high 10, critical 15. Severidad final = max(base_severity, banda del score: ≥85 critical, ≥65 high, ≥40 medium, si no low).
5. Supresión: si existe correlación de la misma regla y `group_key_value` con `window_end` dentro de `suppression_minutes` → se actualiza (agrega eventos, recalcula) en lugar de crear otra.
6. Correlación nueva → análisis IA → si severidad ≥ `correlation.min_alert_severity` crea alerta + notificaciones (in-app a analistas/admin; Slack si severidad ≥ `notifications.slack_min_severity`) → bitácora (`module=correlation`).

Reglas iniciales (seed): 
1. **Compromiso de credenciales vía VPN** — group_by username; AD `auth_failure` ≥3 + VPN `vpn_connect` ≥1; high, base 55.
2. **Reconocimiento seguido de acceso remoto** — group_by src_ip; firewall `port_scan`/`connection_blocked` ≥1 + VPN `vpn_auth_failure`/`vpn_connect` ≥1; medium, base 45.
3. **Endpoint comprometido con escalamiento de privilegios** — group_by username; EDR `malware_detected`/`suspicious_process` ≥1 + AD `privilege_change`/`group_membership_change` ≥1; critical, base 70.
4. **Campaña multi-etapa** — group_by username; min_source_types 3, sin condiciones específicas, min_events 4; critical, base 65.
5. **Campaña multi-etapa por IP** — igual que 4 con group_by src_ip.

### 6.6 IA (`/ai`)
| Método y ruta | Permiso | Notas |
|---|---|---|
| GET `/ai/status` | ai:read | `{enabled, provider:"ollama", base_url, model, reachable, available_models: string[], langchain_version, langflow: {configured, url: string|null, reachable}}` |
| GET `/ai/analyses?correlation_id&page&page_size` | ai:read | `Page<AiAnalysis>` |
| POST `/ai/test` | ai:write | `{prompt?}` → `{ok, model, response, duration_ms}` (prueba de conectividad, prompt fijo si no se envía) |

```ts
AiAnalysis = { id; correlation_id; provider: "ollama"|"deterministic"; model; prompt_version; status: "success"|"fallback"|"failed";
  observed_facts: {statement: string; event_ids: number[]}[]; inferences: {statement: string; confidence: "low"|"medium"|"high"}[];
  attack_patterns: {technique_id: string; name: string; evidence_event_ids: number[]}[]; risk_classification: Severity;
  recommendations: string[]; narrative: string; duration_ms; error|null; created_at }
```

Cadena LangChain: `ChatPromptTemplate` (system con reglas anti-inyección + humano con eventos serializados entre `<<<EVENTS_JSON` / `EVENTS_JSON>>>`) → `ChatOllama(format="json")` → validación Pydantic → post-validación: se eliminan `event_ids` inexistentes; hechos sin evidencia se descartan. Si falla/timeout/IA deshabilitada → análisis determinista (`provider="deterministic"`, `status="fallback"`) construido solo con los datos.

### 6.7 Alertas e incidentes
| Método y ruta | Permiso | Notas |
|---|---|---|
| GET `/alerts?status&severity&assigned_to_id&search&date_from&date_to&page&page_size` | alerts:read | `Page<Alert>` |
| GET `/alerts/{id}` | alerts:read | `AlertDetail` |
| PATCH `/alerts/{id}` | alerts:write | `{status?, severity?, assigned_to_id?, comment?}` cada cambio → `alert_history` + auditoría |
| POST `/alerts/{id}/comments` | alerts:write | `{comment}` |
| POST `/alerts/{id}/incident` | incidents:write | `{title?, description?, severity?, assigned_to_id?}` → `Incident` |
| GET `/incidents?status&severity&assigned_to_id&search&date_from&date_to&page&page_size` | incidents:read | `Page<Incident>` |
| POST `/incidents` | incidents:write | `{title, description, severity, assigned_to_id?, alert_ids?: number[]}` |
| GET `/incidents/{id}` | incidents:read | `IncidentDetail` |
| PATCH `/incidents/{id}` | incidents:write | `{status?, severity?, assigned_to_id?, resolution?, comment?}` (`resolved` exige `resolution`) |
| POST `/incidents/{id}/actions` | incidents:write | `{action_type: IncidentActionType, description}` |

```ts
UserRef = { id: number; username: string; full_name: string }
Alert = { id; title; description; severity; status; risk_score; correlation_id|null; assigned_to: UserRef|null;
  created_at; updated_at; resolved_at|null; incident_ids: number[] }
HistoryEntry = { id; user: UserRef|null; action: string; action_type?: string|null; field|null; old_value|null; new_value|null; comment|null; created_at }
AlertDetail = Alert & { correlation: Correlation|null; events: SecurityEvent[]; ai_analysis: AiAnalysis|null; history: HistoryEntry[] }
Incident = { id; code; title; description; severity; status; assigned_to: UserRef|null; created_by: UserRef|null;
  opened_at; resolved_at|null; resolution|null; updated_at; alert_count: number }
IncidentDetail = Incident & { alerts: Alert[]; history: HistoryEntry[] }
```

### 6.8 Auditoría (`/audit`)
| Método y ruta | Permiso | Notas |
|---|---|---|
| GET `/audit/logs?user_id&username&module&action&result&date_from&date_to&page&page_size` | audit:read | `Page<AuditLog>` |
| GET `/audit/logs/filters` | audit:read | `{modules: string[], actions: string[]}` |
| GET `/audit/verify` | audit:read | `{valid: boolean, checked: number, first_invalid_id: number|null}` |
| POST `/audit/module-sessions/enter` | 🔑 | `{module}` → `{id, entered_at}` (también crea audit_log `module_enter`) |
| POST `/audit/module-sessions/{id}/exit` | 🔑 (propietario) | → `{id, exited_at, duration_seconds}` (audit_log `module_exit`) |
| GET `/audit/module-sessions?user_id&module&date_from&date_to&page&page_size` | audit:read | `Page<ModuleSession>` |

```ts
AuditLog = { id; user_id|null; username|null; ip_address|null; user_agent|null; module; action; entity_type|null;
  entity_id|null; result: AuditResult; details: object|null; created_at; hash: string }
ModuleSession = { id; user_id; username; module; entered_at; exited_at|null; duration_seconds|null; ip_address|null }
```

Acciones auditadas obligatorias: `login` (success/failure/denied por bloqueo), `logout`, `token_refresh`, `password_change`, `password_reset_request`, `password_reset_confirm`, `module_enter`, `module_exit`, `create`/`update`/`delete`/`status_change`/`role_change` en usuarios, roles, permisos, fuentes, reglas, configuración, IoC, alertas, incidentes; `correlation_run`, `ai_analysis`, `notification_sent`, `report_generated`, `access_denied` (403).

### 6.9 Dashboard (`/dashboard`)
GET `/dashboard/summary?date_from&date_to&source_type&severity&status` (dashboard:read). Default últimas 24 h. `status` filtra alertas/incidentes.
```ts
DashboardSummary = {
  period: { date_from: string; date_to: string };
  kpis: { total_events; correlated_events; duplicate_events; correlations; alerts; open_alerts; pending_incidents; critical_incidents; mean_risk_score: number };
  events_by_source: { source_type: string; source_name: string; count: number }[];
  events_timeline: { bucket: string; total: number; info: number; low: number; medium: number; high: number; critical: number }[]; // hora o día según rango
  risk_distribution: { severity: string; count: number }[];   // de eventos
  alerts_by_status: { status: string; count: number }[];
  top_ips: { ip: string; count: number; source_types: string[]; max_severity: string }[];          // top 10
  suspicious_users: { username: string; risk_score: number; events: number; source_types: string[]; correlations: number }[]; // top 10
  recent_correlations: Correlation[];  // últimas 8
  services: ServiceHealth[];
}
```

### 6.10 Reportes (`/reports`)
| Método y ruta | Permiso | Notas |
|---|---|---|
| GET `/reports/types` | reports:read | `[{key, name, category: "operational"|"executive", description}]` |
| POST `/reports/generate` | reports:generate | `{report_type, format: "pdf"|"docx"|"xlsx", date_from, date_to, filters?: {source_type?, severity?, status?}}` → archivo binario con `Content-Disposition: attachment; filename=...` |
| GET `/reports/history?page&page_size` | reports:read | `Page<{id, report_type, format, filters, file_name, size_bytes, generated_by: UserRef|null, created_at}>` |

Tipos: operacionales `events_summary`, `events_by_source`, `correlations`, `alerts`, `incidents`, `analyst_activity`, `event_history`; gerenciales `executive_summary`, `kpis`, `alert_trends`, `risk_distribution`, `incident_trends`, `correlation_effectiveness`. Todos con encabezado (plataforma, organización, título, periodo, filtros, fecha de generación, usuario), tablas y gráficos (PDF/XLSX con gráficos; DOCX con gráficos como imagen matplotlib) y, en gerenciales, recomendaciones generales basadas en los datos.

### 6.11 Notificaciones, configuración, IoC, salud
| Método y ruta | Permiso | Notas |
|---|---|---|
| GET `/notifications/me?unread_only&page&page_size` | 🔑 | `Page<Notification>` propias + broadcast in-app |
| GET `/notifications/me/unread-count` | 🔑 | `{count}` |
| PATCH `/notifications/{id}/read` · POST `/notifications/read-all` | 🔑 | 204 |
| GET `/notifications?channel&status&page&page_size` | notifications:read | todas (incluye Slack con su estado) |
| POST `/notifications/test-slack` | notifications:write | `{status, detail}` |
| GET `/config` | config:read | `ConfigItem[]` (secretos enmascarados `"••••••"`) |
| PUT `/config/{key}` | config:write | `{value}` → `ConfigItem` (validación de tipo por clave) |
| GET/POST `/iocs`, PUT/DELETE `/iocs/{id}` | iocs:read / iocs:write | `Page<Ioc>`; filtros `ioc_type, is_active, search` |
| GET `/health` | 🔓 | `{status:"ok", version, time}` |
| GET `/health/services` | health:read | `ServiceHealth[]` |
| GET `/admin/sessions` · DELETE `/admin/sessions/{id}` | sessions:manage | sesiones activas de todos los usuarios |

```ts
Notification = { id; channel; title; message; severity; related_type|null; related_id|null; status; is_read; error|null; created_at; sent_at|null }
ConfigItem = { key; value: unknown; category; description; is_secret; updated_at; updated_by: UserRef|null }
Ioc = { id; ioc_type; value; description|null; severity; source|null; is_active; created_at }
ServiceHealth = { name: "postgresql"|"ollama"|"n8n"|"slack"|"langflow"|"scheduler"; status: ServiceStatus; latency_ms: number|null; detail: string; checked_at: string }
```

### 6.12 Integración n8n (`/integrations/n8n`, 🤖)
| Método y ruta | Notas |
|---|---|
| POST `/integrations/n8n/correlate` | `{groups: [{group_key_type, group_key_value, event_ids: number[], source_types: string[]}], window_start, window_end}` → ejecuta el motor restringido a esos grupos (trigger `n8n`), IA, persistencia, alertas. Respuesta `{run_id, correlations: [{correlation_id, created: bool, severity, risk_score, alert_id|null, narrative, notify_slack: bool, slack_text}]}` |
| POST `/integrations/n8n/audit` | `{action, details}` → registra en bitácora con `username="n8n"`, `module="automation"` |
| GET `/integrations/n8n/heartbeat` | `{ok: true}` (usado por el health check) |

Flujo n8n `n8n/workflows/sentinelx-correlation.json`: **Schedule Trigger** (cada 15 min) → **Postgres** (SELECT eventos no duplicados de la ventana) → **Code** (agrupar por src_ip / username, calcular tipos de fuente) → **IF** (≥2 tipos de fuente) → **HTTP Request** POST `/integrations/n8n/correlate` (LangChain + Ollama en el backend, persistencia PostgreSQL) → **IF** notify_slack → **Slack** (webhook) → **HTTP Request** POST `/integrations/n8n/audit` (bitácora).

## 7. Frontend

- Stack: React 18, TypeScript estricto, Vite, Tailwind CSS 3, **Radix UI** (Dialog, DropdownMenu, Select, Tabs, Tooltip, Switch, AlertDialog, Popover) envueltos en componentes `src/components/ui/*` estilo shadcn, `lucide-react`, Recharts, `@xyflow/react` (mapa de correlaciones), TanStack Query, React Router 6, axios, react-hook-form + zod, sonner (toasts), date-fns.
- Estructura: `src/api/` (cliente axios con interceptores JWT/refresh, un módulo por recurso + tipos en `src/types/api.ts` que reflejan este contrato), `src/auth/` (AuthContext, `RequirePermission`, `usePermission`), `src/components/ui|layout|common/`, `src/features/<modulo>/` (páginas y componentes por módulo), `src/hooks/` (`useModuleTracking` → enter/exit de módulo al cambiar de ruta), `src/lib/` (formatos, etiquetas de enums, colores de severidad).
- Layout: sidebar lateral colapsable con secciones (Operación: Dashboard, Eventos, Correlaciones, Alertas, Incidentes; Inteligencia: Análisis IA, Reglas, IoC; Gestión: Fuentes, Reportes; Administración: Usuarios, Roles, Bitácora, Sesiones, Configuración, Salud de servicios; Ayuda), barra superior con usuario, roles, campana de notificaciones (polling 30 s), menú perfil/logout. Elementos del menú ocultos si falta el permiso; rutas protegidas con `RequirePermission` (403 page).
- Tema oscuro SOC (fondos slate/zinc 900–950, acentos azul/cian, colores de severidad: info gris, low azul, medium ámbar, high naranja, critical rojo).
- Todas las tablas: paginación servidor, filtros, estados vacío/carga/error. Acciones destructivas con AlertDialog. Toasts para resultados.
- Pruebas: Vitest + React Testing Library (+ jsdom).
