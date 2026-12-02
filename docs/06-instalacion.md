# SentinelX — Guía de instalación y despliegue

SentinelX soporta dos modalidades de despliegue completamente reproducibles: **contenedores con Docker Compose** y **ejecución nativa sobre Windows / Linux**.

---

## 1. Requisitos previos

### Modalidad Docker Compose
- Docker Engine 24+ y Docker Compose v2.
- 4 GB de RAM libres mínimo (recomendado 8 GB cuando se ejecuta Ollama con modelos locales).

### Modalidad nativa (Windows 10/11 o Windows Server)
- **Python 3.11+** (`venv` incluido).
- **Node.js 20 LTS+** y `npm` 10+.
- **PostgreSQL 16 o 18** en ejecución local (`localhost:5432`).
- **Ollama** instalado localmente (`http://localhost:11434`) con el modelo `qwen:0.5b` descargado (`ollama pull qwen:0.5b`).
- **n8n** (opcional, vía `npx n8n` o instalación local; si no está activo, el planificador interno del backend mantiene operativa la correlación periódica).

---

## 2. Despliegue con Docker Compose

1. En la raíz del repositorio, cree el archivo `.env` a partir de la plantilla:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Edite `.env` y reemplace todos los valores `CHANGE_ME_*` por secretos robustos (`POSTGRES_PASSWORD`, `JWT_SECRET_KEY` de al menos 32 caracteres, `SERVICE_API_KEY` y `N8N_ENCRYPTION_KEY`).
3. Construya e inicie la plataforma:
   ```powershell
   docker compose up -d --build
   ```
4. Descargue el modelo ligero en el contenedor de Ollama:
   ```powershell
   docker exec -it sentinelx-ollama ollama pull qwen:0.5b
   ```
5. Si desea levantar también **LangFlow** (perfil opcional):
   ```powershell
   docker compose --profile langflow up -d
   ```
6. Verifique los servicios:
   - Interfaz web SOC: `http://localhost:8080`
   - Salud del backend: `http://localhost:8000/api/v1/health`
   - Documentación OpenAPI: `http://localhost:8000/docs`
   - Consola n8n: `http://localhost:5678`

---

## 3. Despliegue nativo paso a paso (Windows PowerShell)

### 3.1 Preparación de PostgreSQL

Ejecute `infra/sql/init-db.sql` (ajustando la contraseña del rol `sentinelx`) con `psql` como superusuario para crear las bases `sentinelx` y `sentinelx_test` configuradas en zona horaria `UTC`:

```powershell
psql -U postgres -f .\infra\sql\init-db.sql
```

### 3.2 Configuración e inicio del backend

1. Cree el entorno virtual e instale dependencias:
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\pip.exe install -r requirements-dev.txt
   ```
2. Copie `backend/.env.example` a `backend/.env` y configure `DATABASE_URL`, `TEST_DATABASE_URL`, `JWT_SECRET_KEY` y `SERVICE_API_KEY`.
3. Ejecute migraciones y carga semilla idempotente, o utilice directamente el script automatizado desde la raíz:
   ```powershell
   .\infra\scripts\start-backend.ps1 -Reload
   ```
   El backend quedará escuchando en `http://localhost:8000`.

### 3.3 Configuración e inicio del frontend

En una nueva ventana de PowerShell desde la raíz del proyecto:

```powershell
.\infra\scripts\start-frontend.ps1
```

Vite abrirá la consola SOC en `http://localhost:5173` redirigiendo `/api` hacia `http://localhost:8000`.

### 3.4 Configuración de Ollama

Verifique que el servidor de Ollama esté activo y cuente con el modelo configurado:

```powershell
ollama pull qwen:0.5b
ollama list
```

### 3.5 Importación del flujo en n8n

1. Inicie `n8n` mediante el script provisto (propaga automáticamente `SERVICE_API_KEY` y `SENTINELX_API_URL`):
   ```powershell
   .\infra\scripts\start-n8n.ps1
   ```
2. Ingrese a `http://localhost:5678`, cree la credencial PostgreSQL apuntando a la base `sentinelx` e importe el archivo `n8n/workflows/sentinelx-correlation.json`.
3. Active el flujo y, si desea que `n8n` sea el único disparador periódico, desactive `correlation.internal_scheduler_enabled` en **Administración -> Configuración**.

---

## 4. Verificación post-instalación y pruebas

Para ejecutar la suite completa de pruebas unitarias y de integración contra `sentinelx_test` más las pruebas de interfaz:

```powershell
.\infra\scripts\run-tests.ps1
```

Comprobaciones recomendadas tras la instalación:
1. Iniciar sesión en la consola web y verificar los indicadores en **Salud de servicios**.
2. Probar cambio de tema **Claro / Oscuro**, idioma **ES / EN** y comandos del **Chatbot por voz y texto** (`"Modo oscuro"`, `"Cambia a inglés"`, `"Ir a bitácora"`).
3. Ejecutar **Verificar integridad** y **Exportar CSV** en el módulo **Bitácora** (`GET /api/v1/audit/verify` debe reportar `valid: true`, incluyendo eventos de módulos `ui` y `chatbot`).
4. Generar un reporte `PDF`, `DOCX` y `XLSX` desde el módulo **Reportes**.

---

## 5. Despliegue en Hosting Gratuito + Streamlit Community Cloud

SentinelX está preparado para desplegarse sin costo con **HTTPS** (requisito obligatorio del navegador para habilitar el micrófono de Web Speech API):

### 5.1 Base de datos PostgreSQL (Neon o Supabase Free)
1. Cree un proyecto PostgreSQL gratuito en **Neon** o **Supabase** y copie la URL de conexión (`DATABASE_URL`).
2. `backend/app/core/database.py` normaliza automáticamente `postgres://` / `postgresql://` a `postgresql+psycopg://` y aplica `SET TIME ZONE 'UTC'` mediante un listener compatible con **PgBouncer**.

### 5.2 Backend FastAPI (Render Free)
1. Conecte el repositorio de GitHub en **Render** usando el archivo raíz `render.yaml` (o cree un Web Service Docker apuntando a `backend/Dockerfile`, el cual escucha dinámicamente en `${PORT:-8000}` con healthcheck `/api/v1/health/live`).
2. Defina las variables de entorno secretas en Render:
   - `DATABASE_URL`: cadena PostgreSQL de Neon/Supabase.
   - `JWT_SECRET_KEY` y `SERVICE_API_KEY`: secretos aleatorios de al menos 32 caracteres.
   - `CORS_ORIGINS` y `FRONTEND_URL`: URL HTTPS de su frontend en Vercel.
   - `CHATBOT_PROVIDER`: `auto` (o `openai` / `gemini`).
   - `OPENAI_API_KEY`: clave de API de OpenAI (modelo por defecto `gpt-4o-mini`, `CHATBOT_MAX_TOKENS=280` y fallbacks `gpt-4.1-nano,gpt-4.1-mini` para minimizar consumo de crédito). Opcionalmente `GEMINI_API_KEY` (`gemini-2.5-flash`).
   - `SEED_DEMO_DATA`: `true` para poblar usuarios y reglas iniciales.
3. Ejecute migraciones (`alembic upgrade head`) y carga inicial (`python scripts/seed.py`) en el comando de inicio o consola de Render.

### 5.3 Frontend React (Vercel Free)
1. Importe el repositorio en **Vercel** configurando **Root Directory** = `frontend`.
2. `frontend/vercel.json` ya configura el fallback SPA y `Permissions-Policy: microphone=(self)`.
3. Defina las variables de entorno en Vercel:
   - `VITE_API_URL`: `https://<tu-backend>.onrender.com/api/v1`
   - `VITE_STREAMLIT_URL`: `https://<tu-motor-ia>.streamlit.app`

### 5.4 Motor de IA en Python (Streamlit Community Cloud)
1. Ingrese a [share.streamlit.io](https://share.streamlit.io), seleccione el repositorio de GitHub y configure:
   - **Main file path**: `ai_engine/app.py`
   - **Python version**: `3.11`
2. `ai_engine/requirements.txt` utiliza ruedas CPU de PyTorch (`--extra-index-url https://download.pytorch.org/whl/cpu`) y el repositorio incluye el dataset (`ai_engine/data/`) y artefactos precalculados (`ai_engine/artifacts/`) para arrancar en segundos dentro del límite gratuito de memoria.
3. Copie la URL resultante y colóquela en `VITE_STREAMLIT_URL` en Vercel para enlazar directamente desde SentinelX.
