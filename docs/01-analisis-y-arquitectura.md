# SentinelX — Fase 1: Análisis de requerimientos y arquitectura

## 1. Fuente de requerimientos

`Caso03.docx` — **Correlación multi-fuente de eventos** (prioridad Alta):

| Elemento | Contenido del caso |
|---|---|
| Vacío | Los SIEM open source correlacionan con reglas estáticas por fuente; cruzar VPN + EDR + firewall + AD con contexto LLM requiere talento escaso. |
| Impacto | Detectar campañas que cada fuente aislada no ve. Control ISO/IEC 27001 **A.8.16 (actividades de monitoreo)**. |
| Herramienta | n8n + LangChain (narrativa de correlación). |
| Arquitectura | **F**: mapa de eventos correlacionados · **L**: agregación en n8n Code + resumen LLM · **D**: `events`, `correlations`. |
| Flujo | Cron (ventana 15 min) → PostgreSQL (extraer eventos) → Code (agrupar por IP/usuario) → IF cruces sospechosos → LangChain (narrativa) → PostgreSQL → Slack → Bitácora. |
| Stack | n8n Code nodes, Ollama. |

`Prompt.docx` amplía el caso a una plataforma empresarial completa (módulos 5.1–5.9, seguridad, UI SOC, modelo de datos, pruebas, despliegue).

## 2. Requerimientos funcionales (RF)

| ID | Requerimiento | Origen |
|---|---|---|
| RF-01 | Dashboard operacional/gerencial con KPIs, series temporales, top IPs, usuarios sospechosos, estado de servicios y filtros. | Prompt 5.1 |
| RF-02 | Gestión de fuentes (VPN, EDR, Firewall, AD) extensible, con estado, tipo de integración y última sincronización. | Prompt 5.2 |
| RF-03 | Ingesta, normalización a modelo unificado, deduplicación, consulta histórica y trazabilidad de eventos. | Prompt 5.3 |
| RF-04 | Motor de correlación multi-fuente periódico (ventana 15 min configurable), agrupación IP/usuario, reglas configurables, reducción de falsos positivos. | Caso03 + 5.4 |
| RF-05 | Narrativa LLM (LangChain + Ollama) que separa hechos, inferencias y recomendaciones, sin inventar evidencia. | Caso03 + 5.5 |
| RF-06 | Alertas e incidentes con estados nueva / en investigación / confirmada / descartada / resuelta, asignación, observaciones e historial. | Prompt 5.6 |
| RF-07 | Usuarios, roles (Administrador, Analista SOC, Supervisor, Auditor), permisos y RBAC frontend + backend; recuperación de contraseña. | Prompt 5.7 |
| RF-08 | Bitácora inmutable: login/logout, IP, módulo, acción, entrada/salida de módulos, resultado; filtros. | Caso03 + 5.8 |
| RF-09 | Reportes operacionales y gerenciales en PDF, DOCX y XLSX con periodo y filtros. | Prompt 5.9 |
| RF-10 | Notificaciones Slack + in-app. | Caso03 + 4 |
| RF-11 | Orquestación con n8n (Cron → Postgres → Code → IF → LangChain → Postgres → Slack → Bitácora). | Caso03 |

**Adicionales (sección 6 del prompt, diferenciados):** configuración general, reglas de correlación, catálogo IoC, notificaciones, estado de integraciones / salud de servicios, sesiones activas, parámetros de IA, centro de ayuda.

## 3. Requerimientos no funcionales (RNF)

Seguridad por diseño (bcrypt, JWT con rotación de refresh, RBAC, ORM parametrizado, CORS, secretos en `.env`, errores sin fuga de información, defensa contra *prompt injection* tratando los eventos como datos no confiables), bitácora con cadena de hash + trigger que impide UPDATE/DELETE, índices en columnas de filtrado, API documentada con OpenAPI, pruebas automatizadas, despliegue reproducible con Docker Compose.

## 4. Vacíos técnicos detectados y decisiones

| Vacío | Decisión | Motivo |
|---|---|---|
| El caso no define el formato de los eventos de cada fuente. | Normalizadores por tipo de fuente hacia un esquema unificado (`event_type`, `src_ip`, `username`, `hostname`, `severity`, ...). | Permite correlación entre fuentes heterogéneas y agregar fuentes nuevas. |
| No hay fuentes reales conectadas. | Endpoint de ingesta con clave por fuente (`X-Ingest-Key`) + **simulador de escenarios claramente marcado como DEMO**. | Regla "no inventar integraciones". |
| n8n puede no estar disponible. | El backend expone la lógica de correlación como servicio; n8n la orquesta. Existe un *scheduler* interno de respaldo configurable. | Resiliencia; el flujo n8n sigue siendo el camino principal. |
| Modelos LLM pequeños producen JSON inválido o alucinaciones. | Salida JSON validada con Pydantic; se descartan IDs de evento inexistentes; *fallback* determinista etiquetado como tal. | "La IA no debe inventar eventos". |
| Slack requiere credenciales. | Adaptador por webhook; sin `SLACK_WEBHOOK_URL` la notificación queda en estado `simulated`. | Mecanismo de simulación identificado. |
| SMTP no especificado para recuperación de contraseña. | Token de un solo uso con hash en BD; entrega por SMTP si está configurado, si no se registra en el log técnico (modo desarrollo). | Seguridad y transparencia. |
| Entorno sin Docker. | Se entregan Dockerfiles + `docker-compose.yml`, y además scripts de ejecución nativa (PostgreSQL, Ollama y n8n locales). | Despliegue verificable en la máquina actual. |

## 5. Arquitectura

```mermaid
flowchart LR
  subgraph Fuentes
    VPN; EDR; FW["Firewall"]; AD["Active Directory"]
  end
  Fuentes -->|"POST /api/v1/ingest/{id}"| API
  subgraph Backend["Backend FastAPI"]
    API["Routers REST"] --> SVC["Servicios"]
    SVC --> NORM["Normalización + dedup"]
    SVC --> CORR["Motor de correlación"]
    SVC --> AI["LangChain"]
    SVC --> REP["Reportes PDF/DOCX/XLSX"]
    SVC --> AUD["Bitácora hash-chain"]
  end
  AI --> OLL["Ollama"]
  N8N["n8n: Cron → Postgres → Code → IF"] -->|"POST /integrations/n8n/correlate"| API
  N8N --> PG
  N8N --> SLK["Slack"]
  SVC --> PG[("PostgreSQL")]
  SVC --> SLK
  UI["Frontend React + Vite"] -->|"JWT"| API
  LF["LangFlow (opcional)"] -.-> OLL
```

El contrato detallado (modelo de datos, endpoints y formatos) está en [02-contrato-tecnico.md](02-contrato-tecnico.md).
