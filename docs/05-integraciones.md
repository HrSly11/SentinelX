# SentinelX — Integraciones (n8n, LangChain, Ollama, LangFlow y Slack)

Este documento describe cómo interactúan los componentes externos y locales con el núcleo de SentinelX, qué variables los gobiernan y cómo operan sus mecanismos explícitos de respaldo o simulación cuando una credencial opcional no está configurada.

---

## 1. Orquestación automatizada con n8n

Archivo del flujo: [`n8n/workflows/sentinelx-correlation.json`](../n8n/workflows/sentinelx-correlation.json)

### 1.1 Secuencia del flujo

1. **Cron 15 min (`scheduleTrigger`):** dispara la ejecución periódica cada 15 minutos.
2. **PostgreSQL Extraer Eventos (`postgres`):** consulta los eventos normalizados no duplicados (`is_duplicate = FALSE`) dentro de la ventana temporal reciente junto con el `source_type` de cada fuente.
3. **Agrupar por IP y Usuario (`code`):** agrupa en memoria por `src_ip` y por `username` (en minúsculas), calcula el conjunto de `source_types` distintos por entidad y filtra únicamente los grupos candidatos con **al menos 2 tipos de fuente independientes**.
4. **IF Cruces Multi-Fuente (`if`):** si no existen cruces multi-fuente, registra el ciclo directamente en la bitácora; si existen candidatos (`source_types.length >= 2`), continúa hacia el motor de correlación.
5. **SentinelX Correlacionar + IA (`httpRequest`):** envía `POST {{$env.SENTINELX_API_URL}}/api/v1/integrations/n8n/correlate` autenticado mediante `X-Service-Key`. El backend evalúa las reglas activas, aplica supresión, ejecuta el análisis con LangChain + Ollama, persiste resultados en PostgreSQL y genera alertas.
6. **IF Notificar Slack (`if`) + Slack Webhook (`httpRequest`):** si el backend indica `notify_slack = true` y existe `SLACK_WEBHOOK_URL`, publica el resumen ejecutivo en el canal SOC de Slack.
7. **Registrar Bitácora SentinelX (`httpRequest`):** invoca `POST /api/v1/integrations/n8n/audit` dejando constancia inmutable de la ejecución bajo `module="automation"`, `username="n8n"`.

### 1.2 Planificador interno de respaldo

Para garantizar operación continua en entornos donde `n8n` aún no haya sido iniciado, el backend incorpora un planificador `APScheduler` gobernable desde Configuración (`correlation.internal_scheduler_enabled` y `correlation.interval_minutes`). Cuando `n8n` asume la orquestación principal en producción, basta con desactivar `correlation.internal_scheduler_enabled` desde la consola web sin reiniciar el servicio.

---

## 2. Cadena de IA con LangChain + Ollama

Implementación: `backend/app/services/ai/prompts.py`, `backend/app/services/ai/analyzer.py` y `backend/app/services/ai/fallback.py`.

### 2.1 Defensa contra *prompt injection* y alucinaciones

- **Aislamiento de datos no confiables:** los campos textuales provenientes de eventos externos se truncan, se limpian de caracteres de control y se neutralizan secuencias delimitadoras (`<<<`, `>>>`, `EVENTS_JSON`) antes de inyectarse dentro del bloque `<<<EVENTS_JSON ... EVENTS_JSON>>>`.
- **Salida estructurada JSON:** `ChatOllama(..., format="json")` obliga al modelo local (`qwen:0.5b` por defecto, configurable en `ai.model`) a emitir un documento JSON estructurado.
- **Post-validación estricta:** el backend valida el esquema con Pydantic y **elimina cualquier identificador en `event_ids` o `evidence_event_ids` que no pertenezca al conjunto real de eventos de la correlación**. Todo hecho observado que quede sin evidencia verificable se descarta.
- **Respaldo determinista explícito:** si `ai.enabled = false`, si Ollama no responde dentro de `ai.timeout_seconds` o si el modelo no produce hechos válidos sustentados en evidencia real, `ai/fallback.py` construye un análisis determinista completo etiquetado explícitamente con `provider = "deterministic"` y `status = "fallback"`.

---

## 3. Flujo visual opcional en LangFlow

Archivo del flujo: [`langflow/flows/correlation-narrative.json`](../langflow/flows/correlation-narrative.json)

Permite a los ingenieros del SOC inspeccionar y experimentar visualmente con la plantilla de prompt y el modelo Ollama local antes de promover ajustes de temperatura o modelo hacia `system_configurations`. Si se define `LANGFLOW_BASE_URL` (por ejemplo `http://localhost:7860`), el módulo de salud e IA verifica su disponibilidad en tiempo real; si se deja vacío, se reporta limpiamente como `not_configured`.

---

## 4. Notificaciones en Slack e In-App

Implementación: `backend/app/services/notification_service.py`.

- **Notificaciones internas (`in_app`):** cada alerta nueva genera notificaciones individuales para los usuarios activos con permiso `alerts:read`, permitiendo lectura independiente desde la campana de la barra superior.
- **Integración Slack (`SLACK_WEBHOOK_URL`):**
  - **Modo conectado:** cuando `SLACK_WEBHOOK_URL` contiene un Incoming Webhook válido y la severidad alcanza `notifications.slack_min_severity`, se realiza `POST` HTTP al webhook y se registra `status="sent"`.
  - **Modo simulado transparente:** cuando `SLACK_WEBHOOK_URL` está vacío, el sistema **no finge un envío externo exitoso**; almacena el registro con `status="simulated"` y detalle `"SLACK_WEBHOOK_URL no configurado — envío simulado"`, auditable en bitácora y en el panel de salud.

---

## 5. Ingesta de fuentes y simulador DEMO

- **Fuentes reales:** cualquier concentrador VPN, consola EDR, firewall o colector de eventos de Active Directory puede remitir JSON crudo a `POST /api/v1/ingest/{source_id}` presentando su encabezado `X-Ingest-Key`.
- **Simulador de escenarios (`DEMO`):** el endpoint `POST /api/v1/events/simulate` y el script `backend/scripts/simulate_events.py` generan telemetría representativa marcada explícitamente con `"_demo": true` en la carga cruda y la procesan por exactamente la misma tubería de normalización, deduplicación, coincidencia IoC y correlación que una fuente productiva.
