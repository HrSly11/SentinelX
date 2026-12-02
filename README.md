# SentinelX — Plataforma SOC de Correlación Multi-Fuente con Asistencia de IA

SentinelX es una plataforma empresarial de monitoreo y operaciones de seguridad (SOC) diseñada para correlacionar telemetría heterogénea proveniente de **VPN**, **EDR**, **Firewall** y **Active Directory**, alineada con el control **ISO/IEC 27001 A.8.16 (Actividades de monitoreo)**.

Combina un motor determinista de correlación multi-fuente, automatización periódica mediante **n8n**, generación de narrativas de análisis estructuradas con **LangChain + Ollama** (con validación anti-alucinación y respaldo determinista), gestión integral de alertas e incidentes, bitácora criptográfica inmutable y reportería ejecutiva/operacional en **PDF**, **DOCX** y **XLSX**.

---

## Arquitectura general

```mermaid
flowchart LR
  subgraph Fuentes["Fuentes de seguridad"]
    VPN["VPN"]
    EDR["EDR"]
    FW["Firewall"]
    AD["Active Directory"]
  end
  Fuentes -->|"POST /api/v1/ingest/{id} (X-Ingest-Key)"| API["Backend FastAPI"]
  N8N["n8n (Cron 15 min)"] -->|"SQL / X-Service-Key"| API
  API --> PG[("PostgreSQL 16/18")]
  API --> OLL["Ollama (LLM local)"]
  API --> SLK["Slack Webhook / Simulado"]
  UI["Frontend React + TypeScript"] -->|"JWT + RBAC"| API
  LF["LangFlow (opcional)"] -.-> OLL
```

---

## Capacidades principales

- **Normalización y deduplicación unificada:** normalizadores por tipo de fuente (`vpn`, `edr`, `firewall`, `active_directory` y genérico), huella SHA-256 en ventana de 24 horas y cruce automático con el catálogo de indicadores de compromiso (IoC).
- **Motor de correlación multi-fuente:** agrupación por `src_ip`, `username` o `hostname`, reglas configurables con umbrales por fuente, puntaje de riesgo ponderado (`0–100`), des-solapamiento de campañas y ventana de supresión contra alertas repetitivas.
- **Análisis asistido por IA sin alucinaciones:** cadena `ChatPromptTemplate | ChatOllama(format="json")` que separa hechos observados (con `event_ids` verificados), inferencias con nivel de confianza, técnicas MITRE ATT&CK y recomendaciones; descarta cualquier identificador inexistente y aplica respaldo determinista etiquetado cuando el modelo local no está disponible.
- **Gestión de casos SOC:** ciclo de vida completo de alertas e incidentes (`new`, `investigating`, `confirmed`, `dismissed`, `resolved`), código secuencial `INC-AAAA-NNNN`, acciones de respuesta y trazabilidad histórica.
- **Experiencia bilingüe y tema adaptable:** interfaz completa en **Español / Inglés (`ES`/`EN`)** con formateo localizado (`es-ES`/`en-US`) y **modo Claro / Oscuro** persistente con soporte en gráficos (`Recharts`), grafos (`React Flow`) y notificaciones.
- **Chatbot asistente por voz y escritura con comandos UI:** asistente SOC integrado en la interfaz web con entrada por texto y **voz (Web Speech API)** + síntesis de voz opcional. Consume **OpenAI (`gpt-4o-mini` + fallbacks económicos con límite estricto de tokens)** u opcionalmente **Google Gemini (`gemini-2.5-flash`)** desde el servidor, con respaldo determinista para ejecutar comandos como *"Modo oscuro"*, *"Modo claro"*, *"Cambia a inglés"*, *"Switch to Spanish"* o navegación entre módulos.
- **Seguridad y auditoría inmutable:** contraseñas con `bcrypt`, JWT con rotación y detección de reúso de `refresh_token`, bloqueo temporal por intentos fallidos, RBAC en 4 roles (`admin`, `soc_analyst`, `supervisor`, `auditor`), bitácora con cadena hash SHA-256 protegida por trigger PostgreSQL contra `UPDATE` y `DELETE`, trazabilidad de sesiones por módulo, registro de eventos de interfaz/chatbot (`ui`, `chatbot`) y exportación **CSV**.
- **Motor de IA en Python con Streamlit (`ai_engine/`):** aplicación independiente de 8 vistas (Fases 0 a 7) con dataset visual de ciberseguridad (`Malimg / CyberVision-SentinelX`), Nested CV 5×3 + Optuna, pruebas estadísticas, XAI espacial (Grad-CAM++, mapas de atención, IoU/Dice), inferencia robusta (MC-Dropout + Split Conformal), selector bilingüe `ES/EN` y lista para **Streamlit Community Cloud**.
- **Reportes ejecutivos y operacionales:** 13 tipos de reporte exportables en `PDF` (ReportLab), `DOCX` (python-docx + Matplotlib) y `XLSX` (openpyxl con gráficos nativos).

---

## Estructura del repositorio

| Ruta | Descripción |
|---|---|
| `backend/` | API REST en FastAPI, modelos SQLAlchemy 2, migraciones Alembic, chatbot OpenAI/Gemini, servicios de negocio, scripts y suite `pytest`. |
| `frontend/` | Aplicación SPA en React 18, TypeScript, Vite, Tailwind CSS (claro/oscuro + ES/EN + chatbot por voz/texto), Radix UI, Recharts, React Flow y config `vercel.json`. |
| `ai_engine/` | Motor de IA en Python con **Streamlit** (Fases 0–7, PyTorch CPU, XAI, Optuna, bilingüe ES/EN) + dataset visual `ai_engine/data/`. |
| `datasets/` | Datasets reproducibles exportados de telemetría SOC multi-fuente (`soc_telemetry_events.csv`/`.json`, `soc_iocs.csv`) y documentación de ambos datasets (`datasets/README.md`). |
| `render.yaml` | Blueprint de despliegue gratuito para el backend FastAPI en Render. |
| `n8n/workflows/` | Flujo importable `sentinelx-correlation.json` (Cron 15 min -> PostgreSQL -> Code -> IF -> API -> Slack -> Bitácora). |
| `langflow/flows/` | Flujo visual importable `correlation-narrative.json` sobre Ollama. |
| `infra/` | Scripts PowerShell de arranque nativo y plantillas SQL de inicialización. |
| `docs/` | Análisis de arquitectura, contrato técnico, modelo de datos, referencia de API, integraciones, instalación y manual de usuario. |

---

## Inicio rápido

### Opción A — Ejecución con Docker Compose

1. Copie `.env.example` a `.env` y defina contraseñas y claves seguras (`POSTGRES_PASSWORD`, `JWT_SECRET_KEY`, `SERVICE_API_KEY`, `N8N_ENCRYPTION_KEY`).
2. Levante los servicios:
   ```bash
   docker compose up -d --build
   docker exec -it sentinelx-ollama ollama pull qwen:0.5b
   ```
3. Acceda a la plataforma en `http://localhost:8080` y a la documentación OpenAPI en `http://localhost:8000/docs`.

### Opción B — Ejecución nativa en Windows (PowerShell)

1. Configure `backend/.env` a partir de `backend/.env.example`.
2. Inicie el backend (ejecuta validación de BD, migración Alembic y carga inicial idempotente):
   ```powershell
   .\infra\scripts\start-backend.ps1 -Reload
   ```
3. En otra terminal, inicie el frontend:
   ```powershell
   .\infra\scripts\start-frontend.ps1
   ```
4. Opcionalmente, inicie `n8n` e importe `n8n/workflows/sentinelx-correlation.json`:
   ```powershell
   .\infra\scripts\start-n8n.ps1
   ```

---

## Credenciales iniciales de demostración

Creadas automáticamente por `backend/scripts/seed.py` (modificables mediante variables `SEED_*_PASSWORD`; exclusivamente para entornos de evaluación):

| Usuario | Contraseña por defecto | Rol | Alcance principal |
|---|---|---|---|
| `admin` | `Admin#2026!` | Administrador | Administración total de plataforma, usuarios, fuentes, reglas y sesiones. |
| `analista` | `Analista#2026!` | Analista SOC | Investigación de eventos, correlaciones, alertas, incidentes, IA e IoC. |
| `supervisor` | `Supervisor#2026!` | Supervisor | Monitoreo gerencial y generación de los 13 reportes en PDF/DOCX/XLSX. |
| `auditor` | `Auditor#2026!` | Auditor | Revisión de bitácora inmutable, sesiones por módulo y verificación de cadena hash. |

---

## Ejecución de pruebas automatizadas

```powershell
.\infra\scripts\run-tests.ps1
```

O directamente para el backend:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Documentación técnica

1. [Análisis de requerimientos y arquitectura](docs/01-analisis-y-arquitectura.md)
2. [Contrato técnico](docs/02-contrato-tecnico.md)
3. [Modelo de datos](docs/03-modelo-datos.md)
4. [Referencia de API REST](docs/04-api.md)
5. [Integraciones: n8n, LangChain, Ollama, LangFlow y Slack](docs/05-integraciones.md)
6. [Guía de instalación y despliegue](docs/06-instalacion.md)
7. [Manual de usuario](docs/07-manual-usuario.md)
