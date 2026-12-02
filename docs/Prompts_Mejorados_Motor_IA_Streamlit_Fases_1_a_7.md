# Especificación e Ingeniería de Prompts Mejorados — Motor de IA Científico y Explicable en Streamlit para SentinelX (Fases 0 a 7)

## 1. Contexto Arquitectónico y Especificaciones Técnicas Base (SentinelX)

**SentinelX** es una plataforma empresarial de correlación multi-fuente de eventos de ciberseguridad (Caso 03 — Prioridad Alta, alineado con el control **ISO/IEC 27001 A.8.16 Actividades de monitoreo**) que integra telemetría de **Active Directory (AD)**, **VPN**, **EDR** y **Firewall**.

Como extensión analítica y científica de aprendizaje profundo e inteligencia artificial explicable (**XAI**), se diseña e implementa el **Motor de IA Visual y Contextual de SentinelX en Streamlit (`ai_engine/`)**, cuyo objetivo es clasificar, auditar estadísticamente, explicar visualmente (mediante **Grad-CAM++**, **Mapas de Atención** y **Máscaras de Segmentación de Anomalías**) y cuantificar la incertidumbre de firmas visuales de ciberamenazas representadas como **byteplots y espectrogramas 2D multifuente** (inspirados en el estándar público **Malimg Dataset** de Nataraj et al. y matrices de correlación espectral **CyberVision-SentinelX**).

### 1.1 Taxonomía de Clases del Dominio (`CyberVision-SentinelX / Malimg`)
El dataset público estructurado consta de $N = 240$ imágenes RGB de $64 \times 64$ píxeles acompañadas de $N = 240$ máscaras binarias de anomalía (*ground-truth*) de $64 \times 64$ píxeles, balanceadas en $4$ clases operativas ($60$ muestras por clase) y agrupadas en $40$ campañas o lotes de captura independientes (`group_id`: `GRP-001` a `GRP-040`, $6$ muestras por grupo) para garantizar **cero fuga de datos entre grupos** (*group data leakage*):

| ID | Nombre de Clase (`class_name`) | Fuente Primaria | Técnica MITRE ATT&CK | Patrón Visual (Byteplot / Espectrograma 2D) | Severidad Base |
|---|---|---|---|---|---|
| `0` | `Benigno_Operativo` | `active_directory` | `N/A (Tráfico Legítimo)` | Textura espectral uniforme de baja entropía con bandas periódicas suaves de autenticación y navegación estándar. | `10` (Baja) |
| `1` | `FuerzaBruta_VPN_AD` | `vpn` | `T1110 - Brute Force` | Ráfagas horizontales de alta frecuencia en el canal rojo/verde correspondientes a intentos fallidos repetitivos por IP/usuario. | `65` (Media-Alta) |
| `2` | `Malware_EDR_Byteplot` | `edr` | `T1059 / T1027 - Obfuscated Payload` | Bloques densos de alta entropía de Shannon ($H > 7.2$ bits/byte) localizados en secciones `.text`/`.rsrc` del binario empaquetado. | `85` (Alta) |
| `3` | `Exfiltracion_APT_Multifuente` | `firewall` | `T1048 - Exfiltration Over Alternative Protocol` | Patrón diagonal cruzado multifuente (AD + VPN + EDR + Firewall) con núcleos brillantes de transferencia sostenida y balizamiento C2. | `96` (Crítica) |

### 1.2 Partición Estratificada por Clase y Agrupada por Campaña (`70 % / 15 % / 15 %`)
Siguiendo estrictamente el diseño experimental sin fuga de grupos (`StratifiedGroupKFold`), las $240$ muestras ($60$ por clase, $10$ grupos por clase) se dividen de forma exacta en:

| Clase | Desarrollo (70 %) | Validación (15 %) | Prueba (15 %) | Total por Clase |
|---|---|---|---|---|
| `Benigno_Operativo` | 42 (7 grupos) | 9 (1.5 eq. / sin solape) | 9 (1.5 eq. / sin solape) | 60 |
| `FuerzaBruta_VPN_AD` | 42 | 9 | 9 | 60 |
| `Malware_EDR_Byteplot` | 42 | 9 | 9 | 60 |
| `Exfiltracion_APT_Multifuente` | 42 | 9 | 9 | 60 |
| **Total Global** | **168 (70.0 %)** | **36 (15.0 %)** | **36 (15.0 %)** | **240 (100.0 %)** |

### 1.3 Arquitecturas PyTorch Evaluadas
1. **`CyberCNN_Attention`**: Red convolucional profunda de 3 bloques (`Conv2d + BatchNorm2d + GELU`) equipada con un módulo de atención dual canal-espacial (**CBAM / Spatial-Channel Gate**) que expone explícitamente tanto los mapas de activación de la última capa convolucional (para **Grad-CAM++**) como el mapa de atención espacial 2D.
2. **`ResNet_CyberLite`**: Arquitectura residual con conexiones de salto (*skip connections*), bloques residuales cuello de botella ligero y compuerta de atención espacial focalizada en anomalías de byteplot.
3. **`ViT_Hybrid_PatchAttention`**: Arquitectura híbrida Convolucional-Transformer con *stem* convolucional y bloque **Multi-Head Self-Attention (`nn.MultiheadAttention`)** sobre parches espaciales ($8 \times 8$ tokens), que expone la matriz de pesos de atención por parche proyectada al espacio 2D original.

---

## 2. Fase 0: Preparación (Estructura del Proyecto, Dependencias y Configuración del DeepSeek / Ollama Harness)

### Especificación de Fase 0
Antes de ejecutar las Fases 1 a 7, el entorno debe contar con una arquitectura modular limpia en `ai_engine/`, las bibliotecas científicas instaladas (`streamlit`, `torch`, `optuna`, `scikit-learn`, `scipy`, `matplotlib`, `reportlab`, `python-docx`, `openpyxl`, `pandas`, `numpy`, `Pillow`) y el conector **DeepSeek / Ollama Harness** configurado para redactar automáticamente las secciones de **Interpretabilidad** y **Explicabilidad** de cada tabla y figura.

```
SentinelX/
└── ai_engine/
    ├── app.py                          # Aplicación principal Streamlit (Fases 0 a 7)
    ├── config.py                       # Constantes, rutas, clases, hiperparámetros y splits
    ├── requirements.txt                # Dependencias del motor de IA en Streamlit
    ├── harness/
    │   ├── __init__.py
    │   └── deepseek_harness.py         # Arnés LLM (DeepSeek API / Ollama local / Narrador Científico Determinista)
    ├── data/
    │   ├── __init__.py
    │   ├── dataset_builder.py          # Generador reproducible Malimg/CyberVision-SentinelX (imágenes + máscaras + CSV)
    │   ├── metadata.csv                # Metadatos completos de las 240 muestras y grupos
    │   └── raw/
    │       ├── images/                 # 240 imágenes RGB 64x64 (.png)
    │       └── masks/                  # 240 máscaras binarias ground-truth 64x64 (.png)
    ├── models/
    │   ├── __init__.py
    │   └── architectures.py            # CyberCNN_Attention, ResNet_CyberLite, ViT_Hybrid_PatchAttention
    ├── engine/
    │   ├── __init__.py
    │   ├── nested_cv_trainer.py        # Validación Cruzada Anidada (5 outer x 3 inner) + Optuna
    │   ├── explainability.py           # Grad-CAM++, Mapas de Atención y Métricas IoU/Dice/Pointing Game
    │   ├── stats_and_inference.py      # Pruebas paramétricas/no paramétricas, Conformal Prediction, MC-Dropout, Severidad
    │   └── exporter.py                 # Figuras a 600 DPI y exportación a PDF, Word (.docx) y Excel (.xlsx)
    ├── artifacts/                      # Pesos PyTorch (.pt), resultados de Nested CV (.json) y trials Optuna (.csv)
    ├── exports/                        # Figuras a 600 DPI y reportes generados (.pdf, .docx, .xlsx)
    ├── scripts/
    │   └── run_pipeline.py             # Ejecución integral por CLI con telemetría en tiempo real
    └── tests/
        └── test_ai_engine.py           # Suite de pruebas automatizadas pytest
```

### Prompt Mejorado — Fase 0: Preparación e Inicialización del Arnés DeepSeek / Ollama

```text
Actúa como Arquitecto Principal de Machine Learning e Ingeniero de Ciberseguridad para la plataforma SentinelX.
Construye el módulo base de preparación (Fase 0) para una aplicación científica de Deep Learning y XAI en Streamlit ubicada en `ai_engine/`.

REQUERIMIENTOS TÉCNICOS OBLIGATORIOS:
1. Estructura Modular:
   - Implementa `ai_engine/config.py` definiendo semillas deterministas (`SEED = 42`), rutas de artefactos, las 4 clases del dominio (`Benigno_Operativo`, `FuerzaBruta_VPN_AD`, `Malware_EDR_Byteplot`, `Exfiltracion_APT_Multifuente`), proporciones exactas de partición (`70 % Desarrollo`, `15 % Validación`, `15 % Prueba`) y espacios de búsqueda de hiperparámetros por defecto.
2. Configuración del DeepSeek / Ollama Harness (`ai_engine/harness/deepseek_harness.py`):
   - Diseña la clase `DeepSeekHarness` con soporte jerárquico para tres proveedores sin puntos únicos de falla:
     a) API compatible con DeepSeek (`DEEPSEEK_API_KEY`, `DEEPSEEK_BASE_URL=https://api.deepseek.com/v1`, modelo `deepseek-chat` o `deepseek-reasoner`).
     b) Servidor local Ollama (`OLLAMA_BASE_URL=http://127.0.0.1:11434`, modelos `qwen2.5:3b` o `qwen:0.5b`).
     c) Narrador Científico Determinista (`deterministic-scientific-v1`) parametrizado con los valores reales de las tablas y métricas calculadas (evitando cualquier alucinación numérica).
   - El arnés debe exponer un método `generate_interpretation_and_explanation(context_type, title, metrics_payload)` que devuelva un diccionario estructurado con dos claves obligatorias en español técnico neutro:
     - `interpretabilidad`: lectura matemática y estadística rigurosa de los valores observados (magnitudes, dispersión, p-valores, intervalos de confianza, tendencias).
     - `explicabilidad`: mecanismo causal dentro del modelo o del dominio de ciberseguridad (entropía de byteplots, topología de ataque MITRE ATT&CK, activaciones convolucionales, implicación para el analista SOC).
3. Verificación de Entorno en UI:
   - Muestra en Streamlit el estado de versiones de Python, PyTorch, Optuna, Scikit-Learn, SciPy, ReportLab, python-docx y OpenPyXL, junto con un probador interactivo del arnés DeepSeek/Ollama.
```

---

## 3. Fase 1: MVP — Módulo de Datos

### Prompt Mejorado — Fase 1: MVP — Módulo de Datos

```text
Actúa como Científico de Datos Senior especializado en Visión por Computador aplicada a Ciberseguridad (análisis visual de byteplots de malware y espectrogramas de telemetría correlacionada en SentinelX).
Implementa el Módulo de Datos completo (Fase 1) dentro de `ai_engine/` e intégralo en la interfaz de Streamlit.

REQUERIMIENTOS TÉCNICOS OBLIGATORIOS:
1. Carga de Imágenes de Dataset Público (`Malimg / CyberVision-SentinelX`) y Soporte de Carga Personalizada:
   - Construye `ai_engine/data/dataset_builder.py` para generar y persistir en disco un dataset reproducible de 240 imágenes RGB de 64x64 píxeles (`ai_engine/data/raw/images/*.png`) y sus 240 máscaras binarias ground-truth de anomalías de 64x64 píxeles (`ai_engine/data/raw/masks/*.png`) distribuidas en 4 clases balanceadas (60 imágenes por clase):
     * `Benigno_Operativo` (tráfico base de baja entropía)
     * `FuerzaBruta_VPN_AD` (patrones estriados de ráfagas de autenticación fallida T1110)
     * `Malware_EDR_Byteplot` (secciones de alta entropía empaquetadas T1027/T1059)
     * `Exfiltracion_APT_Multifuente` (trazas diagonales multifuente y balizas C2 T1048)
   - Permite además cargar imágenes externas mediante `st.file_uploader` para inspección y catalogación inmediata.
2. Editor Interactivo de Metadata (`metadata.csv`):
   - Genera y carga `ai_engine/data/metadata.csv` con las columnas obligatorias: `sample_id`, `filename`, `mask_filename`, `class_name`, `class_id`, `group_id` (40 campañas independientes `GRP-001`..`GRP-040`), `source_modality` (`active_directory`, `vpn`, `edr`, `firewall`), `split` (`Desarrollo (70 %)`, `Validación (15 %)`, `Prueba (15 %)`), `shannon_entropy`, `byte_density`, `mean_intensity`, `std_intensity`, `mask_area_ratio`, `ioc_matched`, `mitre_technique`, `base_severity`.
   - Integra un editor interactivo en Streamlit (`st.data_editor`) con filtros por clase, fuente y partición, validación de tipos y botón de guardado persistente en `metadata.csv`.
3. Visualización del Dataset:
   - Muestra una galería interactiva de muestras que presente simultáneamente: (a) Imagen RGB 64x64 del byteplot/espectrograma, (b) Máscara binaria ground-truth de la región anómala, (c) Superposición térmica de la máscara sobre la imagen original y (d) Histograma RGB de intensidades por canal.
4. Validación de Grupos (Prevención de Fuga de Datos / Group Leakage):
   - Ejecuta y muestra una auditoría formal de integridad de grupos (`group_id`) verificando matemáticamente que la intersección de grupos entre `Desarrollo (70 %)`, `Validación (15 %)` y `Prueba (15 %)` sea exactamente el conjunto vacío ($\text{Overlap} = 0$), así como entre los pliegues generados por `StratifiedGroupKFold(n_splits=5)`.
   - Incluye prueba $\chi^2$ de homogeneidad de clases entre particiones y resumen de distribución de grupos por pliegue.
5. Estadística Descriptiva con Tablas y Gráficos con Interpretabilidad y Explicabilidad:
   - Calcula tablas de estadística descriptiva paramétrica (Media, Desviación Estándar, IC 95 %) y no paramétrica (Mediana, Rango Intercuartílico IQR, Mínimo, Máximo, Asimetría y Curtosis) por clase para `shannon_entropy`, `byte_density`, `mean_intensity`, `std_intensity` y `mask_area_ratio`, incluyendo prueba ómnibus de Kruskal-Wallis y ANOVA de una vía.
   - Genera gráficos de violín/caja (*boxplots* + distribuciones de densidad) y matrices de correlación de características.
   - Cada tabla y cada gráfico debe ir acompañado de su bloque estructurado de **Interpretabilidad** (qué indican estadísticamente las medias, medianas, IQR y p-valores) y **Explicabilidad** (por qué la física del byteplot de malware o exfiltración APT produce esa firma estadística y cómo guía la detección en SentinelX).
```

---

## 4. Fase 2: Módulo de Entrenamiento

### Prompt Mejorado — Fase 2: Módulo de Entrenamiento (Validación Cruzada Anidada 5x3 + Optuna)

```text
Actúa como Investigador Principal en Deep Learning y Optimización Bayesiana para Ciberseguridad en SentinelX.
Implementa el Módulo de Entrenamiento completo (Fase 2) en `ai_engine/engine/nested_cv_trainer.py` y su interfaz interactiva en Streamlit.

REQUERIMIENTOS TÉCNICOS OBLIGATORIOS:
1. Tabla de Partición Estricta del Dataset:
   - Presenta y valida la tabla oficial de partición estratificada y agrupada por campaña (`group_id` sin fuga):

     | Clase | Desarrollo (70 %) | Validación (15 %) | Prueba (15 %) |
     |---|---|---|---|
     | Benigno_Operativo | 42 | 9 | 9 |
     | FuerzaBruta_VPN_AD | 42 | 9 | 9 |
     | Malware_EDR_Byteplot | 42 | 9 | 9 |
     | Exfiltracion_APT_Multifuente | 42 | 9 | 9 |
     | Total | 168 (70 %) | 36 (15 %) | 36 (15 %) |

2. Selector de Modelos en PyTorch (`ai_engine/models/architectures.py`):
   - Implementa y permite seleccionar individualmente o entrenar comparativamente tres arquitecturas reales en PyTorch para entradas $3 \times 64 \times 64$:
     * `CyberCNN_Attention` (Bloques Conv2d + BatchNorm + atención espacial y de canal CBAM).
     * `ResNet_CyberLite` (Bloques residuales con conexiones skip + compuerta de atención espacial).
     * `ViT_Hybrid_PatchAttention` (Convolutional stem + Multi-Head Self-Attention sobre parches espaciales).
3. Hiperparámetros Asumidos y Detallados:
   - Documenta en una tabla técnica cada hiperparámetro fijo y cada hiperparámetro optimizado por Optuna: tasa de aprendizaje (`lr` en $[3\times 10^{-4}, 5\times 10^{-3}]$ escala logarítmica), decaimiento de pesos (`weight_decay` en $[10^{-5}, 10^{-2}]$), tasa de abandono (`dropout` en $[0.10, 0.45]$), dimensión oculta del clasificador (`hidden_dim` $\in \{32, 64, 96\}$), optimizador (`AdamW` vs `RMSprop`), tamaño de lote (`batch_size`), número de épocas y función de pérdida (`CrossEntropyLoss` con suavizado de etiquetas opcional).
4. Estructura Exacta de Validación Cruzada Anidada (Nested Cross-Validation 5x3 con Optuna):
   - Implementa sin atajos la siguiente estructura algorítmica:
     * Definir `5 folds externos` (`StratifiedGroupKFold(n_splits=5)`) sobre el conjunto de desarrollo/entrenamiento agrupado por `group_id`.
     * Definir `3 inner folds por fold` (`StratifiedGroupKFold(n_splits=3)`) dentro de cada `outer_train`.
     * Dentro de CADA fold externo $k \in \{1, 2, 3, 4, 5\}$:
       1. Ejecutar un estudio **Optuna** (`TPESampler(seed=42)`, `MedianPruner`) buscando los mejores hiperparámetros sobre los `3 inner folds` maximizando `F1-Macro` promedio interno.
       2. Reentrenar un modelo nuevo desde cero con los mejores hiperparámetros (`best_params_k`) utilizando la totalidad de `outer_train` del fold $k$, registrando la curva de aprendizaje época por época (`train_loss`, `val_loss`, `train_f1`, `val_f1`).
       3. Evaluar **UNA SOLA VEZ** el modelo reentrenado sobre `outer_val` del fold $k$ (evitando cualquier fuga de información de validación externa hacia la selección de hiperparámetros).
     * Agregar los resultados de los **5 folds externos** (exactamente 1 observación independiente por fold externo: $n = 5$ observaciones por modelo), calculando Media, Desviación Estándar, Mediana, IQR e Intervalo de Confianza al 95 %.
5. Integración con Scripts y Monitoreo en Tiempo Real:
   - Provee el script ejecutable `ai_engine/scripts/run_pipeline.py` para ejecución desatendida por consola y un panel en Streamlit con barra de progreso en tiempo real (`st.progress`, `st.status`), telemetría por pliegue externo/interno y persistencia automática de pesos `.pt` y métricas JSON/CSV en `ai_engine/artifacts/`.
6. Tablas y Gráficos con Interpretabilidad y Explicabilidad:
   - Muestra tablas detalladas de los 5 folds externos, hiperparámetros ganadores por fold y curvas de convergencia (pérdida y F1 por época), cada una con su bloque de **Interpretabilidad** y **Explicabilidad** generado por el arnés.
```

---

## 5. Fase 3: Módulo de Evaluación

### Prompt Mejorado — Fase 3: Módulo de Evaluación y Pruebas Estadísticas

```text
Actúa como Bioestadístico e Ingeniero de Evaluación de Modelos de IA para Ciberseguridad en SentinelX.
Implementa el Módulo de Evaluación exhaustiva (Fase 3) en `ai_engine/engine/stats_and_inference.py` y su vista en Streamlit.

REQUERIMIENTOS TÉCNICOS OBLIGATORIOS:
1. Métricas por Modelo (en los 5 Folds Externos y en el Conjunto de Prueba Holdout 15 %):
   - Calcula y tabula para `CyberCNN_Attention`, `ResNet_CyberLite` y `ViT_Hybrid_PatchAttention`: Exactitud (`Accuracy`), Exactitud Balanceada (`Balanced Accuracy`), Precisión Macro (`Precision`), Sensibilidad/Exhaustividad Macro (`Recall`), Especificidad Macro (`Specificity`), `F1-Macro`, `F1-Weighted`, Coeficiente de Correlación de Matthews (`MCC`), Cohen's `Kappa`, `ROC-AUC` multiclase (One-vs-Rest), `PR-AUC` (Average Precision) y `Brier Score` de calibración probabilística.
2. Matrices de Confusión:
   - Genera matrices de confusión tanto en conteos absolutos como normalizadas por fila (tasas de verdaderos positivos y errores de clasificación cruzada entre amenazas) para cada arquitectura.
3. Curvas ROC y Precision-Recall (PR):
   - Grafica curvas ROC multiclase (por clase y macro-promedio) y curvas Precision-Recall con sus valores de área bajo la curva (AUC) y umbral operativo óptimo de Youden.
4. Pruebas Estadísticas Paramétricas y No Paramétricas:
   - Aplica un protocolo estadístico riguroso sobre las observaciones de los folds externos y las predicciones del conjunto de prueba:
     * **Prueba de Normalidad de Shapiro-Wilk** ($W$, $p$-valor) sobre las 5 observaciones de los folds externos de cada modelo para determinar si la distribución del desempeño cumple el supuesto de normalidad.
     * **Prueba Paramétrica t de Student Pareada** ($t$, $p$-valor, tamaño del efecto $d$ de Cohen) comparando pares de modelos sobre los mismos folds externos.
     * **Prueba No Paramétrica de Rangos con Signo de Wilcoxon** ($W^+$, $p$-valor) para muestras pareadas sin supuesto gaussiano.
     * **Prueba Ómnibus No Paramétrica de Friedman** ($\chi^2_F$, $p$-valor) para comparar simultáneamente las 3 arquitecturas a través de los bloques de validación cruzada.
     * **Prueba U de Mann-Whitney** sobre las distribuciones de probabilidades asignadas a amenazas reales frente a tráfico benigno.
     * **Prueba de McNemar** ($\chi^2$ con corrección de continuidad, $p$-valor exacto) sobre la tabla de contingencia $2 \times 2$ de aciertos/errores discordantes entre pares de modelos en el conjunto de prueba.
     * **Intervalos de Confianza Bootstrap al 95 %** ($B = 1,000$ remuestreos con reemplazo) para `F1-Macro`, `ROC-AUC` y `MCC`.
5. Tablas y Gráficos con Interpretabilidad y Explicabilidad:
   - Acompaña cada tabla comparativa, matriz de confusión, curva ROC/PR y tabla de contrastes de hipótesis con su análisis automático de **Interpretabilidad** (significancia estadística al nivel $\alpha = 0.05$, potencia, calibración) y **Explicabilidad** (impacto operativo en la tasa de falsos positivos y falsos negativos del SOC de SentinelX).
```

---

## 6. Fase 4: Módulo de Explicabilidad (XAI)

### Prompt Mejorado — Fase 4: Módulo de Explicabilidad (Grad-CAM++, Mapas de Atención y Máscaras)

```text
Actúa como Investigador Especialista en Inteligencia Artificial Explicable (XAI) y Visión Forense en Ciberseguridad para SentinelX.
Implementa el Módulo de Explicabilidad (Fase 4) en `ai_engine/engine/explainability.py` y su panel interactivo en Streamlit.

REQUERIMIENTOS TÉCNICOS OBLIGATORIOS:
1. Implementación Matemática Real de Grad-CAM++ en PyTorch:
   - Registra *forward hooks* y *backward hooks* sobre la última capa convolucional de la red seleccionada para capturar los mapas de activación $A^k \in \mathbb{R}^{H' \times W'}$ y los gradientes exactos $\frac{\partial Y^c}{\partial A_{ij}^k}$ respecto al logit de la clase predicha o auditada $Y^c$.
   - Calcula los coeficientes de ponderación pixel-wise de segundo y tercer orden propios de **Grad-CAM++** (Chattopadhay et al.):
     $$\alpha_{ij}^{kc} = \frac{\left(\frac{\partial Y^c}{\partial A_{ij}^k}\right)^2}{2\left(\frac{\partial Y^c}{\partial A_{ij}^k}\right)^2 + \sum_{a,b} A_{ab}^k \left(\frac{\partial Y^c}{\partial A_{ij}^k}\right)^3 + \varepsilon}$$
   - Calcula los pesos de importancia por canal $w_k^c = \sum_{i,j} \alpha_{ij}^{kc} \cdot \text{ReLU}\left(\frac{\partial Y^c}{\partial A_{ij}^k}\right)$ y el mapa de saliencia $L_{\text{Grad-CAM++}}^c = \text{ReLU}\left(\sum_k w_k^c A^k\right)$, interpolándolo bilinealmente a $64 \times 64$ y normalizándolo en $[0, 1]$.
2. Extracción y Visualización de Mapas de Atención:
   - Extrae el mapa de atención espacial 2D directamente del módulo de atención de la arquitectura (`SpatialAttentionGate` en CNN/ResNet o matriz de pesos `MultiheadAttention` proyectada espacialmente en ViT), interpolado a $64 \times 64$.
3. Visualización y Evaluación Cuantitativa de Máscaras de Anomalía:
   - Genera la máscara binaria explicativa predicha umbralizando la saliencia combinada (Grad-CAM++ / Atención en el percentil $P_{75}$) y compárala pixel a pixel contra la máscara *ground-truth* (`masks/*.png`) de la amenaza.
   - Calcula para cada muestra y de forma agregada por clase y modelo:
     * **IoU (Intersection over Union / Índice de Jaccard)**: $\frac{|M_{\text{pred}} \cap M_{\text{gt}}|}{|M_{\text{pred}} \cup M_{\text{gt}}|}$.
     * **Coeficiente Dice (F1 Espacial)**: $\frac{2 |M_{\text{pred}} \cap M_{\text{gt}}|}{|M_{\text{pred}}| + |M_{\text{gt}}|}$.
     * **Precisión y Exhaustividad de Píxeles Anómalos**.
     * **Pointing Game Accuracy**: porcentaje de muestras donde el píxel de máxima activación $(\arg\max_{i,j} L_{\text{Grad-CAM++}}^c)$ cae dentro de la máscara *ground-truth* de la anomalía cibernética.
4. Tablas y Gráficos con Interpretabilidad y Explicabilidad:
   - Presenta un panel comparativo de 5 vistas sincronizadas (Imagen Original, Máscara Ground-Truth, Mapa de Calor Grad-CAM++, Mapa de Atención Espacial y Superposición de Contorno de Máscara Predicha vs Real) junto con tablas/gráficos de IoU, Dice y Pointing Game dotados de **Interpretabilidad** y **Explicabilidad** forense.
```

---

## 7. Fase 5: Módulo de Reportes

### Prompt Mejorado — Fase 5: Módulo de Reportes Científicos y Ejecutivos (600 DPI + PDF / Word / EXCEL)

```text
Actúa como Editor Científico e Ingeniero de Automatización de Reportes Ejecutivos y Forenses para SentinelX.
Implementa el Módulo de Reportes (Fase 5) en `ai_engine/engine/exporter.py` y su interfaz de generación y descarga en Streamlit.

REQUERIMIENTOS TÉCNICOS OBLIGATORIOS:
1. Tablas con Interpretabilidad y Explicabilidad:
   - Consolida todas las tablas maestras del estudio (Distribución y Estadística Descriptiva del Dataset, Partición 70/15/15 y Auditoría de Grupos, Resultados de Validación Cruzada Anidada 5x3 con Optuna, Evaluación Comparativa de Modelos, Pruebas Estadísticas Paramétricas/No Paramétricas y Métricas de Explicabilidad Espacial IoU/Dice/Pointing Game), incluyendo debajo de cada tabla su párrafo formal de **Interpretabilidad** y **Explicabilidad**.
2. Generación de Figuras Científicas a 600 DPI con Interpretabilidad y Explicabilidad:
   - Renderiza y persiste en disco (`ai_engine/exports/figures_600dpi/*.png`) todas las figuras clave configurando explícitamente `dpi=600` en Matplotlib y metadatos PNG (`(600, 600)` DPI verificables mediante `PIL.Image.info['dpi']`):
     * `fig01_dataset_distributions_600dpi.png`: Distribuciones de entropía, densidad de bytes y auditoría de grupos sin fuga.
     * `fig02_nested_cv_learning_curves_600dpi.png`: Desempeño en los 5 folds externos y curvas de convergencia de entrenamiento/validación.
     * `fig03_confusion_matrices_roc_pr_600dpi.png`: Matrices de confusión y curvas ROC / Precision-Recall multiclase.
     * `fig04_statistical_tests_ci_600dpi.png`: Intervalos de confianza Bootstrap 95 % y matriz de p-valores (Wilcoxon, t-test, McNemar).
     * `fig05_explainability_gradcam_attention_masks_600dpi.png`: Panel multipropósito con Grad-CAM++, Mapas de Atención y Máscaras IoU/Dice.
     * `fig06_inference_conformal_severity_600dpi.png`: Calibración Conformal Prediction, incertidumbre MC-Dropout y descomposición de severidad.
     * `fig07_optuna_optimization_analysis_600dpi.png`: Historia de optimización Optuna, importancia de hiperparámetros y frente de Pareto.
   - Cada figura debe contar con pie de figura técnico, sección de **Interpretabilidad** y sección de **Explicabilidad**.
3. Exportación Multiformato Profesional (PDF, Word y EXCEL):
   - **PDF (`Reporte_Motor_IA_SentinelX.pdf`)**: Generado con `ReportLab`, con portada institucional, índice, tablas estilizadas, figuras incrustadas a alta resolución y bloques de interpretabilidad/explicabilidad.
   - **Word (`Reporte_Motor_IA_SentinelX.docx`)**: Generado con `python-docx`, con estilos tipográficos limpios (cero símbolos Markdown crudos como `**` o `` ` ``), tablas con encabezados sombreados, imágenes incrustadas y narrativas completas.
   - **EXCEL (`Reporte_Motor_IA_SentinelX.xlsx`)**: Generado con `openpyxl`, estructurado en múltiples hojas (`Resumen_Ejecutivo`, `Dataset_Estadistica`, `Nested_CV_5x3`, `Evaluacion_y_Pruebas_Estad`, `Explicabilidad_XAI`, `Trials_Optuna`, `Interpretabilidad_Narrativa`) con formato numérico, encabezados corporativos y ancho de columnas autoajustado.
```

---

## 8. Fase 6: Módulo de Inferencia (Pruebas Estadísticas Robustas)

### Prompt Mejorado — Fase 6: Módulo de Inferencia Individual con Pruebas Estadísticas Robustas, Severidad y Explicación

```text
Actúa como Ingeniero Principal de Inferencia Confiable (Trustworthy AI), Cuantificación de Incertidumbre y Respuesta a Incidentes SOC para SentinelX.
Implementa el Módulo de Inferencia Individual (Fase 6) en `ai_engine/engine/stats_and_inference.py` y su consola interactiva en Streamlit.

REQUERIMIENTOS TÉCNICOS OBLIGATORIOS:
1. Predicción Individual Multimodelo:
   - Permite seleccionar cualquier muestra del conjunto de Prueba (`Prueba (15 %)`) o subir una imagen nueva de byteplot/espectrograma ($64 \times 64$ o redimensionada automáticamente), eligiendo la arquitectura PyTorch entrenada (`CyberCNN_Attention`, `ResNet_CyberLite` o `ViT_Hybrid_PatchAttention`).
2. Pruebas Estadísticas Robustas por Predicción Individual:
   - **Predicción Conformal (Split Conformal Prediction)**: Calibra los puntajes de no-conformidad $s_i = 1 - \hat{p}(y_i \mid x_i)$ sobre el conjunto de `Validación (15 %)`. Para la muestra evaluada $x_{\text{test}}$, calcula el **$p$-valor conformal empírico** para cada clase $c$:
     $$p_c(x_{\text{test}}) = \frac{1 + \sum_{i=1}^{n_{\text{cal}}} \mathbb{I}\left(s_i \ge 1 - \hat{p}(c \mid x_{\text{test}})\right)}{n_{\text{cal}} + 1}$$
     y construye el conjunto de predicción garantizado $\mathcal{C}_{1-\alpha}(x_{\text{test}}) = \{c : p_c(x_{\text{test}}) > \alpha\}$ con nivel de cobertura nominal $1 - \alpha = 95\%$ ($\alpha = 0.05$).
   - **Intervalo de Confianza al 95 % mediante Monte-Carlo Dropout / Bootstrap Estocástico ($T = 30$ pasadas)**: Activa las capas de Dropout durante la inferencia ($T = 30$ realizaciones estocásticas) para estimar la media $\bar{p}_c$, desviación estándar epistémica $\sigma_{p_c}$ y el IC 95 % $[P_{2.5}, P_{97.5}]$ de la probabilidad predicha.
   - **Entropía Predictiva de Shannon e Información Mutua**: Calcula $H(\hat{p}) = -\sum_{c=1}^4 \hat{p}_c \log_2(\hat{p}_c)$ (rango $[0, 2]$ bits) y la incertidumbre epistémica para auditar ambigüedad decisional.
   - **Distancia de Mahalanobis / Z-Score Multivariante (Detección Out-of-Distribution - OOD)**: Calcula la distancia estadística del vector de características latentes respecto al centroide de la clase predicha y su $p$-valor $\chi^2$ para alertar posibles ataques *zero-day* fuera de distribución.
3. Cálculo de Severidad Compuesta ($0\text{–}100$):
   - Calcula un índice continuo de **Severidad Operativa ($0\text{–}100$)** y su clasificación (`Baja`, `Media`, `Alta`, `Crítica`) combinando ponderadamente:
     * $50\%$: Probabilidad calibrada de amenaza maliciosa ($1 - \hat{p}(\text{Benigno\_Operativo})$) ajustada por límite inferior del IC 95 %.
     * $25\%$: Intensidad pico y proporción de área activa de la máscara de anomalía detectada por **Grad-CAM++**.
     * $25\%$: Criticidad base de la técnica **MITRE ATT&CK** asociada a la clase predicha.
4. Explicación Visual y Forense Integrada:
   - Genera en vivo para la muestra inferida su panel **Grad-CAM++**, **Mapa de Atención**, **Máscara de Anomalía Predicha** y un dictamen forense estructurado en: *Hechos Observados en la Firma Visual*, *Inferencia Estadística y Conformal*, *Nivel de Severidad Justificado* y *Acciones de Contención Recomendadas para el SOC (ISO 27001 A.8.16)*.
```

---

## 9. Fase 7: Optimización Optuna UI

### Prompt Mejorado — Fase 7: Interfaz de Optimización Bayesiana con Optuna

```text
Actúa como Ingeniero de AutoML y Optimización Hiperparamétrica para sistemas críticos de Ciberseguridad en SentinelX.
Implementa el Módulo de Optimización Optuna UI (Fase 7) en Streamlit conectado directamente a los estudios de validación cruzada anidada y a ejecuciones interactivas bajo demanda.

REQUERIMIENTOS TÉCNICOS OBLIGATORIOS:
1. Configuración Interactiva del Espacio de Búsqueda:
   - Permite al usuario configurar en la interfaz de Streamlit los rangos e hiperparámetros del estudio Optuna (`TPESampler` + `MedianPruner`):
     * Arquitectura objetivo (`CyberCNN_Attention`, `ResNet_CyberLite`, `ViT_Hybrid_PatchAttention`).
     * Rango logarítmico de `learning_rate` ($\text{lr}_{\min}, \text{lr}_{\max}$).
     * Rango logarítmico de `weight_decay`.
     * Rango continuo de `dropout`.
     * Opciones categóricas de `hidden_dim` y `optimizer_name`.
     * Número de trials por fold externo y semilla de reproducibilidad.
   - Incluye un botón para lanzar estudios adicionales de refinamiento en vivo actualizando los registros de trials.
2. Monitoreo de Trials:
   - Muestra una tabla interactiva y filtrable con todos los trials registrados (`trial_id`, `model_name`, `outer_fold`, `state`, `inner_cv_f1_mean`, `inner_cv_f1_std`, `lr`, `weight_decay`, `dropout`, `hidden_dim`, `optimizer_name`, `duration_ms`), junto con KPIs de tasa de completitud, mejor trial global y tiempo medio de evaluación.
3. Visualización Avanzada de Resultados de Optuna (con Interpretabilidad y Explicabilidad):
   - Implementa y renderiza cinco visualizaciones analíticas clave:
     * **Historia de Optimización (*Optimization History*)**: Evolución del valor objetivo (`inner_cv_f1`) por número de trial y curva envolvente del mejor valor acumulado (*best-so-far*).
     * **Importancia de Hiperparámetros (*Hyperparameter Importance*)**: Cuantificación de la contribución relativa de cada hiperparámetro a la varianza del desempeño (basada en correlación de rangos / ANOVA funcional).
     * **Gráfico de Coordenadas Paralelas (*Parallel Coordinates Plot*)**: Trayectorias multidimensionales de hiperparámetros coloreadas por el F1-Macro alcanzado.
     * **Mapa de Contorno / Superficie de Respuesta (*Contour & Slice Plot*)**: Interacción bidimensional entre `learning_rate` y `weight_decay` (o `dropout`) sobre la métrica objetivo.
     * **Frente de Pareto (*Pareto Front*)**: Compromiso multiobjetivo entre **Exactitud/F1-Macro** (maximizar) y **Latencia de Inferencia / Complejidad en ms** (minimizar).
   - Cada visualización y tabla de Optuna debe incluir su bloque automático de **Interpretabilidad** y **Explicabilidad**.
```
