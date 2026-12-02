# Guía Profesional de Presentación — Pruebas de Carga con Apache JMeter 5.6.3 en SentinelX

Esta guía explica cómo presentar y ejecutar en vivo las pruebas de carga, concurrencia y SLA de **SentinelX** frente al docente, tanto **fuera del sistema** (Apache JMeter GUI y Dashboard HTML oficial) como **dentro del propio sistema** (Consola SOC de SentinelX).

---

## 1. Arquitectura de la Prueba Implementada (`SentinelX_LoadTest_Plan.jmx`)

El plan profesional [SentinelX_LoadTest_Plan.jmx](./SentinelX_LoadTest_Plan.jmx) evalúa 3 escenarios concurrentes realistas precedidos por una fase de inicialización segura:

1. **`00 - setUp Thread Group` (1 hilo × 1 ciclo):**
   - Ejecuta `POST /api/v1/auth/login` una sola vez (respetando el *rate limiter* de seguridad de 10 req/min).
   - Extrae el token `access_token` mediante **JSONPath Extractor** (`$.access_token`) y lo promueve a propiedad global (`SENTINELX_JWT`) mediante **JSR223 PostProcessor (Groovy)**.
   - Descubre automáticamente el `source_id` activo desde `GET /api/v1/sources`.
2. **`01 - Analistas SOC Concurrentes` (20 hilos, Ramp-Up 4 s, 5 ciclos = 800 peticiones):**
   - Simula 20 analistas navegando simultáneamente con *Think Time* aleatorio (`50–150 ms`) por `/api/v1/health`, `/api/v1/dashboard/summary`, `/api/v1/events`, `/api/v1/events/stats`, `/api/v1/correlations`, `/api/v1/alerts`, `/api/v1/incidents` y `/api/v1/audit/logs`.
   - Valida **Response Assertion (`HTTP 200`)**, **JSONPath Assertion** y **Duration Assertion (SLA ≤ 3000 ms)**.
3. **`02 - Sensores Multi-Fuente Concurrentes` (12 hilos, Ramp-Up 4 s, 5 ciclos = 60 ingestas):**
   - Lee eventos heterogéneos (AD, VPN, Firewall, EDR) desde `data/telemetry_payloads.csv` mediante **CSV Data Set Config**.
   - Inyecta eventos reales en `POST /api/v1/events` con `${__UUID()}` único por petición para validar normalización canónica, huella SHA-256, enriquecimiento IoC y persistencia ACID en PostgreSQL (`$.accepted == 1`).
4. **`03 - Motor de IA Streamlit (:8501)` (8 hilos, 5 ciclos = 80 peticiones):**
   - Evalúa la salud (`/_stcore/health`) y respuesta web (`/`) del Motor de IA en Streamlit bajo carga concurrente.

---

## 2. Cómo Presentarlo Frente al Profesor (Paso a Paso)

### Paso A — Presentación DENTRO del Sistema SentinelX (Consola SOC)
1. Abrir el navegador en `http://localhost:5173` e iniciar sesión (`admin` / `Admin#2026!`).
2. Ir al módulo **Salud de servicios** en el menú lateral.
3. Desplazarse al panel **«Pruebas de Carga y Rendimiento (Apache JMeter 5.6.3)»**:
   - Mostrar las tarjetas KPI reales (Muestras Totales, Tasa de Error %, Throughput req/s, Latencia Media/Mediana, Percentiles P95/P99 e Índice APDEX) y la tabla desglosada por endpoint.
   - Hacer clic en el botón **«Abrir Dashboard HTML Oficial de JMeter ↗»** (se abre en `http://localhost:5173/jmeter-report/index.html` con gráficos interactivos oficiales de Apache JMeter: APDEX, Percentiles Over Time, Active Threads, Throughput y Codes Per Second).

### Paso B — Presentación FUERA del Sistema (Apache JMeter GUI en Vivo)
1. Hacer doble clic en `performance\jmeter\Abrir_JMeter_GUI.bat` (o ejecutar `powershell -ExecutionPolicy Bypass -File infra\scripts\run-jmeter.ps1 -Mode gui`).
2. Se abrirá **Apache JMeter 5.6.3** con `SentinelX_LoadTest_Plan.jmx` ya cargado.
3. Explicar al docente el árbol izquierdo:
   - Mostrar las **Variables Globales del Plan** (`USERS_SOC`, `USERS_INGEST`, `USERS_AI`, `RAMP_UP`, `LOOPS`, `SLA_MS`).
   - Mostrar el **`setUp Thread Group`** explicando por qué se centraliza el login JWT (buena práctica para no saturar el *rate limiter* de autenticación).
   - Mostrar el **`CSV Data Set Config`** y las **Aserciones** (`HTTP 200`, `JSONPath`, `Duration SLA`).
4. Seleccionar **«Reporte Agregado P90 / P95 / P99 (Aggregate Report)»** o **«Reporte Resumen (Summary Report)»** y pulsar el botón verde **Play (▶)** para que el docente observe en vivo las peticiones concurrentes entrando con **0.00% de error**.
5. Opcionalmente, abrir la vista **Eventos** en SentinelX (`http://localhost:5173`) y actualizar para comprobar que los eventos inyectados por JMeter quedaron almacenados con huella SHA-256 en PostgreSQL.

### Paso C — Re-ejecutar en Modo CLI Profesional (Sin Interfaz) y Regenerar Dashboard HTML
Hacer doble clic en `performance\jmeter\Ejecutar_Prueba_y_Abrir_Reporte.bat` o ejecutar en PowerShell:
```powershell
powershell -ExecutionPolicy Bypass -File infra\scripts\run-jmeter.ps1 -Mode run -OpenBrowser
```
Para escalar el estrés en vivo frente al docente (por ejemplo, 40 usuarios SOC):
```powershell
powershell -ExecutionPolicy Bypass -File infra\scripts\run-jmeter.ps1 -Mode run -UsersSoc 40 -UsersIngest 20 -Loops 5 -OpenBrowser
```
