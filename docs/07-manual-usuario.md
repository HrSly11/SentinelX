# SentinelX — Manual de usuario de la consola SOC

## 1. Propósito del documento

Este manual describe la operación diaria de la plataforma web **SentinelX**, orientada a equipos de Centros de Operaciones de Seguridad (SOC), supervisores de ciberseguridad, administradores de plataforma y auditores internos. La solución aborda la correlación multi-fuente de eventos de seguridad (VPN, EDR, Firewall y Active Directory) alineada con el control **A.8.16 (Actividades de monitoreo)** de la norma **ISO/IEC 27001:2022**.

---

## 2. Inicio de sesión, perfil y roles RBAC

### 2.1 Autenticación de operadores
1. Acceda a la consola web (`http://localhost:5173` en entorno local de desarrollo o `http://localhost:8080` en despliegue con contenedores).
2. Ingrese su **nombre de usuario** y **contraseña** corporativa y seleccione **Iniciar sesión segura**.
3. En entornos de demostración académica, puede desplegar la sección **Credenciales de evaluación (DEMO)** para autocompletar cualquiera de los cuatro perfiles preconfigurados por `seed.py`.
4. Si supera el umbral de intentos fallidos (`security.max_failed_logins`), la cuenta se bloqueará temporalmente durante los minutos definidos en `security.lockout_minutes`.

### 2.2 Recuperación de contraseña y gestión de sesiones personales
- Desde **¿Olvidó su contraseña?** (`/forgot-password`) puede solicitar un token de un solo uso asociado a su correo electrónico y completar el cambio en `/reset-password`.
- La política de contraseñas exige al menos **10 caracteres**, incluyendo mayúscula, minúscula, número y carácter especial.
- En el menú superior derecho seleccione **Mi perfil y sesiones** (`/profile`) para actualizar su nombre completo, correo electrónico, rotar su contraseña o **revocar sesiones activas** abiertas en otros dispositivos.

### 2.3 Perfiles y segregación de funciones (RBAC)
La barra lateral oculta automáticamente las secciones para las cuales el operador no posee permiso, y las rutas directas muestran una vista **403 Acceso restringido** si se intenta ingresar sin autorización:

| Rol | Alcance operativo |
|---|---|
| **Administrador** (`admin`) | Gobierno integral de usuarios, roles, permisos, fuentes, reglas, parámetros globales, catálogo IoC y revocación de sesiones de terceros. |
| **Analista SOC** (`soc_analyst`) | Monitoreo del dashboard, consulta e ingesta de eventos, simulador DEMO, ejecución de correlaciones, análisis IA, gestión de alertas/incidentes y catálogo IoC. |
| **Supervisor** (`supervisor`) | Seguimiento ejecutivo de KPIs, consulta transversal de operación y generación/descarga de reportes en PDF, DOCX y XLSX. |
| **Auditor** (`auditor`) | Revisión de solo lectura de la bitácora inmutable (`audit_logs`), verificación criptográfica de la cadena SHA-256 y permanencia por módulo. |

---

## 3. Dashboard operacional y ejecutivo (`/dashboard`)

El panel principal consolida el estado de seguridad en tiempo real:
- **Barra de filtros**: permite acotar la ventana temporal (**Últimas 24 h**, **7 días**, **30 días** o rango **Personalizado**), tipo de fuente, severidad y estado de caso.
- **Franja de salud de servicios**: muestra el estado y latencia de PostgreSQL, Ollama, n8n, Slack, LangFlow y el planificador interno.
- **Tarjetas KPI**: eventos totales (con conteo de duplicados filtrados), eventos correlacionados, correlaciones, alertas abiertas, incidentes pendientes, incidentes críticos y puntaje promedio de riesgo (0–100).
- **Visualizaciones interactivas**: serie temporal apilada por severidad, volumen por fuente, distribución de severidad y alertas por estado.
- **Tablas de priorización**: principales direcciones IP de origen y usuarios sospechosos (al hacer clic sobre cualquier fila se abre el explorador de eventos filtrado por dicha entidad), además de accesos directos a las correlaciones recientes.

---

## 4. Gestión de fuentes de telemetría (`/sources`)

Permite administrar los sensores conectados a SentinelX:
1. Seleccione **Registrar fuente** e indique nombre único, tipo (`VPN corporativa`, `EDR / Endpoint`, `Firewall / IDS`, `Active Directory` u `Otra fuente`), tipo de integración, fabricante y estado operativo.
2. Al crear una fuente (o al pulsar **Rotar clave**), el sistema presenta por **única vez** el secreto `X-Ingest-Key` junto con un botón de copiado y un ejemplo HTTP `POST /api/v1/ingest/{id}`.
3. Utilice el botón **Probar** para verificar la operatividad y recencia de sincronización de cada fuente.
4. Las fuentes que ya cuentan con eventos históricos están protegidas contra eliminación accidental para preservar la trazabilidad forense.

---

## 5. Explorador de eventos y simulador DEMO (`/events`)

### 5.1 Búsqueda y trazabilidad de eventos
- Aplique filtros combinados por texto libre, fuente específica, tipo de fuente, tipo de evento normalizado, severidad, IP de origen, usuario, equipo (`hostname`), rango horario, estado de correlación y deduplicación.
- Haga clic en cualquier fila o en **Inspeccionar** para abrir el **Inspector de evento**, donde se visualizan:
  - Campos normalizados, coincidencia con el catálogo IoC y huella SHA-256 (`fingerprint`).
  - Enlace al evento original cuando un registro fue clasificado como duplicado en la ventana de 24 horas.
  - **Línea de tiempo de trazabilidad** (`Recibido` → `Normalizado` → `Deduplicación` → `Almacenado` → `Correlacionado` → `Alerta generada`).
  - Correlaciones relacionadas y pestañas con el **JSON normalizado** y el **JSON crudo (`raw`)**.

### 5.2 Simulador de escenarios multi-fuente (DEMO)
Para pruebas controladas sin sensores físicos conectados:
1. Pulse **Simular escenario (DEMO)**.
2. Elija uno de los cinco escenarios tácticos (`Campaña multi-etapa coordinada`, `Fuerza bruta y compromiso vía VPN`, `Reconocimiento externo e intento de intrusión`, `Compromiso de endpoint y movimiento lateral` o `Tráfico operativo basal`).
3. Ajuste los minutos de antigüedad inicial y confirme **Inyectar escenario DEMO**. Los eventos generados incluyen la marca explícita `raw._demo = true` y atraviesan el flujo real de normalización y deduplicación.

---

## 6. Correlación multi-fuente, reglas e inteligencia artificial

### 6.1 Correlaciones y ejecuciones (`/correlations`)
- La pestaña **Correlaciones detectadas** lista los cruces multi-fuente identificados con su entidad pivote (`IP de origen`, `Usuario` o `Equipo`), sensores involucrados, conteo de eventos, puntaje de riesgo y alerta asociada.
- La pestaña **Historial de ejecuciones** audita cada corrida disparada por **n8n**, el **planificador interno** o de forma **manual**.
- Los usuarios con permiso `correlations:write` pueden pulsar **Ejecutar correlación** indicando la ventana retrospectiva en minutos (15 minutos por defecto).

### 6.2 Mapa interactivo y análisis IA (`/correlations/:id`)
Dentro del detalle de una correlación encontrará:
1. **Selector de estado**: marque el hallazgo como `Nueva`, `Revisada` o `Falso positivo`.
2. **Mapa topológico interactivo**: grafo de tres columnas que conecta la entidad pivote con cada evento normalizado y las fuentes de seguridad correspondientes.
3. **Panel de narrativa y análisis de IA**: estructura claramente diferenciada en:
   - **Narrativa explicativa** en lenguaje claro para operación y gerencia.
   - **Hechos observados** respaldados por píldoras clicables hacia los eventos reales (`EVT-ID`).
   - **Inferencias analíticas** con etiqueta explícita de nivel de confianza (`Alta`, `Media`, `Baja`).
   - **Patrones MITRE ATT&CK** con identificador de técnica y evidencia asociada.
   - **Recomendaciones de respuesta** numeradas.
   - Si Ollama no está disponible o se emplea el motor de respaldo, se muestra un aviso destacado indicando que el análisis fue generado de forma **determinista sin intervención de LLM**.
   - El botón **Re-analizar con IA** permite volver a ejecutar el análisis bajo demanda.

### 6.3 Reglas de correlación (`/rules`) y módulo IA (`/ai`)
- En **Reglas** puede activar/desactivar reglas mediante el interruptor rápido o abrir el constructor dinámico para definir agrupación, ventana temporal, tipos mínimos de fuente, condiciones por tipo de evento, severidad/puntaje base y minutos de supresión.
- En **Análisis IA** (`/ai`) se supervisa la conectividad con Ollama y LangFlow, se ejecutan pruebas interactivas de latencia, se ajustan parámetros `ai.*` y se consulta el historial paginado de análisis.

---

## 7. Gestión de alertas, incidentes y catálogo IoC

### 7.1 Alertas (`/alerts` y `/alerts/:id`)
- Filtre alertas por estado (`Nueva`, `En investigación`, `Confirmada`, `Descartada`, `Resuelta`), severidad, analista responsable y fechas.
- En el detalle de la alerta puede actualizar su estado, severidad y responsable, añadir observaciones técnicas en la bitácora del caso, consultar el resumen de IA y pulsar **Escalar a incidente** para abrir un expediente formal `INC-AAAA-NNNN`.

### 7.2 Incidentes (`/incidents` y `/incidents/:id`)
- Permite crear expedientes nuevos vinculando alertas existentes o gestionar incidentes escalados.
- En la sección **Acciones de respuesta** registre medidas clasificadas por fase (`Investigación`, `Contención`, `Erradicación`, `Resolución` o `Nota operativa`).
- Para cambiar el estado de un incidente a **Resuelta**, es obligatorio completar el campo **Resumen de resolución**.

### 7.3 Catálogo IoC (`/iocs`)
- Administre indicadores de tipo `Dirección IP`, `Dominio`, `Hash de archivo` o `Nombre de usuario`. Los eventos entrantes que coincidan con un IoC activo quedan marcados automáticamente e incrementan la puntuación de riesgo en correlaciones.

---

## 8. Reportes, bitácora de auditoría y administración

### 8.1 Generación de reportes (`/reports`)
1. Seleccione una plantilla **Ejecutiva / Gerencial** (resumen ejecutivo, KPIs, tendencias, efectividad de correlación) u **Operacional SOC** (eventos por fuente, correlaciones, alertas, incidentes, actividad de analistas).
2. Elija el formato documental (**PDF**, **DOCX** o **XLSX**), defina el periodo y los filtros opcionales.
3. Pulse **Generar y descargar** para obtener el archivo binario inmediatamente. Todas las emisiones quedan registradas en la tabla inferior de historial.

### 8.2 Bitácora inmutable y verificación de cadena (`/audit`)
- **Eventos de auditoría**: filtra acciones de inicio/cierre de sesión, cambios administrativos, ejecuciones de correlación, reportes y accesos denegados, permitiendo inspeccionar el detalle JSON y el hash SHA-256 de cada fila.
- Pulse **Verificar integridad de cadena** para comprobar criptográficamente todos los eslabones `prev_hash -> hash` desde el primer registro y confirmar la ausencia de manipulaciones.
- **Permanencia en módulos**: muestra la trazabilidad automática de entrada, salida y duración de cada operador por sección de la plataforma.

### 8.3 Configuración, notificaciones y salud (`/settings`, `/notifications`, `/sessions`, `/health`)
- **Notificaciones**: consulte avisos personales desde el icono de campana superior (actualización automática cada 30 s) o en `/notifications`, revise entregas a Slack (incluyendo envíos en modo `Simulada` cuando no se ha definido `SLACK_WEBHOOK_URL`) y utilice **Probar Slack**.
- **Configuración**: ajuste ventanas de correlación, listas blancas (`allowlist_ips`, `allowlist_users`), umbrales de severidad y parámetros de bloqueo de cuentas.
- **Sesiones activas** (`/sessions`) y **Salud de servicios** (`/health`): permiten a los administradores revocar sesiones globales y verificar el estado operativo de cada componente del ecosistema.
