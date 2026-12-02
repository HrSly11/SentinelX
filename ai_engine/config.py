"""Central configuration, constants, domain classes, and paths for SentinelX AI Engine."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List

SEED: int = 42
IMAGE_SIZE: int = 64
IN_CHANNELS: int = 3
NUM_CLASSES: int = 4
SAMPLES_PER_CLASS: int = 60
TOTAL_SAMPLES: int = NUM_CLASSES * SAMPLES_PER_CLASS  # 240
GROUPS_PER_CLASS: int = 10
TOTAL_GROUPS: int = NUM_CLASSES * GROUPS_PER_CLASS  # 40
SAMPLES_PER_GROUP: int = SAMPLES_PER_CLASS // GROUPS_PER_CLASS  # 6

# Exact split labels required by Phase 2 specification
SPLIT_DEV_LABEL: str = "Desarrollo (70 %)"
SPLIT_VAL_LABEL: str = "Validación (15 %)"
SPLIT_TEST_LABEL: str = "Prueba (15 %)"

SPLIT_RATIOS: Dict[str, float] = {
    SPLIT_DEV_LABEL: 0.70,
    SPLIT_VAL_LABEL: 0.15,
    SPLIT_TEST_LABEL: 0.15,
}

# Directory paths
AI_ENGINE_ROOT: Path = Path(__file__).resolve().parent
PROJECT_ROOT: Path = AI_ENGINE_ROOT.parent
DATA_DIR: Path = AI_ENGINE_ROOT / "data"
RAW_IMAGES_DIR: Path = DATA_DIR / "raw" / "images"
RAW_MASKS_DIR: Path = DATA_DIR / "raw" / "masks"
METADATA_CSV_PATH: Path = DATA_DIR / "metadata.csv"

ARTIFACTS_DIR: Path = AI_ENGINE_ROOT / "artifacts"
MODELS_DIR: Path = ARTIFACTS_DIR / "models"
TRAINING_RESULTS_JSON: Path = ARTIFACTS_DIR / "training_results.json"
EVALUATION_RESULTS_JSON: Path = ARTIFACTS_DIR / "evaluation_results.json"
EXPLAINABILITY_RESULTS_JSON: Path = ARTIFACTS_DIR / "explainability_results.json"
OPTUNA_TRIALS_CSV: Path = ARTIFACTS_DIR / "optuna_trials.csv"

EXPORTS_DIR: Path = AI_ENGINE_ROOT / "exports"
FIGURES_600DPI_DIR: Path = EXPORTS_DIR / "figures_600dpi"
REPORT_PDF_PATH: Path = EXPORTS_DIR / "Reporte_Motor_IA_SentinelX.pdf"
REPORT_DOCX_PATH: Path = EXPORTS_DIR / "Reporte_Motor_IA_SentinelX.docx"
REPORT_XLSX_PATH: Path = EXPORTS_DIR / "Reporte_Motor_IA_SentinelX.xlsx"

_ROOT_PROMPTS_MD = PROJECT_ROOT / "docs" / "Prompts_Mejorados_Motor_IA_Streamlit_Fases_1_a_7.md"
_LOCAL_PROMPTS_MD = ARTIFACTS_DIR / "Prompts_Mejorados_Motor_IA_Streamlit_Fases_1_a_7.md"
PROMPTS_MD_PATH: Path = _ROOT_PROMPTS_MD if _ROOT_PROMPTS_MD.exists() else _LOCAL_PROMPTS_MD

_ROOT_PROMPTS_DOCX = PROJECT_ROOT / "Prompts_Mejorados_Motor_IA_Streamlit_Fases_1_a_7.docx"
_LOCAL_PROMPTS_DOCX = ARTIFACTS_DIR / "Prompts_Mejorados_Motor_IA_Streamlit_Fases_1_a_7.docx"
PROMPTS_DOCX_PATH: Path = _ROOT_PROMPTS_DOCX if _ROOT_PROMPTS_DOCX.exists() else _LOCAL_PROMPTS_DOCX

# Public dataset benchmark specification (Malimg / CyberVision-SentinelX)
CLASS_CATALOG: List[Dict[str, Any]] = [
    {
        "class_id": 0,
        "class_name": "Benigno_Operativo",
        "display_name": "Tráfico y Operación Benigna",
        "source_modality": "active_directory",
        "mitre_technique": "N/A (Operación Legítima)",
        "base_severity": 10.0,
        "description": (
            "Textura espectral armónica de baja entropía generada por autenticaciones "
            "Kerberos/LDAP y sesiones corporativas regulares sin anomalías."
        ),
    },
    {
        "class_id": 1,
        "class_name": "FuerzaBruta_VPN_AD",
        "display_name": "Ataque de Fuerza Bruta VPN / AD",
        "source_modality": "vpn",
        "mitre_technique": "T1110 - Brute Force",
        "base_severity": 66.0,
        "description": (
            "Ráfagas horizontales periódicas de alta densidad en los canales R/G que "
            "codifican múltiples fallos de autenticación concentrados por IP origen."
        ),
    },
    {
        "class_id": 2,
        "class_name": "Malware_EDR_Byteplot",
        "display_name": "Byteplot de Malware Empaquetado (EDR)",
        "source_modality": "edr",
        "mitre_technique": "T1027 / T1059 - Obfuscated Payload",
        "base_severity": 85.0,
        "description": (
            "Núcleo rectangular de muy alta entropía de Shannon correspondiente a secciones "
            "cifradas o empaquetadas (UPX/VMProtect) capturadas por telemetría EDR."
        ),
    },
    {
        "class_id": 3,
        "class_name": "Exfiltracion_APT_Multifuente",
        "display_name": "Exfiltración APT Multifuente (C2 + Salida)",
        "source_modality": "firewall",
        "mitre_technique": "T1048 - Exfiltration Over Alternative Protocol",
        "base_severity": 96.0,
        "description": (
            "Firma diagonal cruzada multifuente (AD + VPN + EDR + Firewall) con focos "
            "intensos de transferencia sostenida y balizamiento hacia comando y control."
        ),
    },
]

CLASS_NAMES: List[str] = [item["class_name"] for item in CLASS_CATALOG]
CLASS_ID_TO_NAME: Dict[int, str] = {item["class_id"]: item["class_name"] for item in CLASS_CATALOG}
CLASS_NAME_TO_ID: Dict[str, int] = {item["class_name"]: item["class_id"] for item in CLASS_CATALOG}
CLASS_TO_META: Dict[str, Dict[str, Any]] = {item["class_name"]: item for item in CLASS_CATALOG}

MODEL_NAMES: List[str] = [
    "CyberCNN_Attention",
    "ResNet_CyberLite",
    "ViT_Hybrid_PatchAttention",
]

MODEL_DESCRIPTIONS: Dict[str, Dict[str, Any]] = {
    "CyberCNN_Attention": {
        "architecture_family": "CNN + Atención Canal-Espacial (CBAM)",
        "backbone_layers": "3 bloques Conv2d (16 -> 32 -> 64) + BatchNorm2d + GELU",
        "attention_mechanism": "SpatialChannelAttentionGate (Squeeze-Excitation + Conv 7x7)",
        "target_conv_layer": "conv_block3",
        "assumed_strengths": "Excelente localización espacial de bloques de malware y estrías de fuerza bruta.",
    },
    "ResNet_CyberLite": {
        "architecture_family": "Red Residual con Conexiones de Salto + Compuerta Espacial",
        "backbone_layers": "Stem Conv + 2 ResidualBlocks (32 -> 64) con atajos 1x1 + SpatialGate",
        "attention_mechanism": "ResidualSpatialAttentionGate (mapa 2D sigmoidal sobre bloque final)",
        "target_conv_layer": "res_block2",
        "assumed_strengths": "Flujo de gradiente estable en validación cruzada anidada y alta precisión multiclase.",
    },
    "ViT_Hybrid_PatchAttention": {
        "architecture_family": "Híbrido Convolucional + Vision Transformer (Multi-Head Self-Attention)",
        "backbone_layers": "Stem Conv 8x8 tokens + MultiheadAttention (4 cabezas) + FeedForward",
        "attention_mechanism": "MultiheadAttention Patch-to-Patch proyectada al plano 2D (64x64)",
        "target_conv_layer": "conv_stem",
        "assumed_strengths": "Captura dependencias globales de largo alcance en exfiltraciones APT multifuente.",
    },
}

DEFAULT_HYPERPARAMETER_SPACE: Dict[str, Any] = {
    "lr_min": 5e-4,
    "lr_max": 4e-3,
    "weight_decay_min": 1e-5,
    "weight_decay_max": 5e-3,
    "dropout_min": 0.10,
    "dropout_max": 0.40,
    "hidden_dims": [32, 64, 96],
    "optimizers": ["AdamW", "RMSprop"],
    "batch_sizes": [16, 24],
    "outer_folds": 5,
    "inner_folds": 3,
    "optuna_trials_per_outer_fold": 3,
    "inner_epochs": 7,
    "outer_retrain_epochs": 12,
}

# Harness configuration
DEEPSEEK_API_KEY: str = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL: str = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")
DEEPSEEK_MODEL: str = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")


def ensure_directories() -> None:
    """Create all required directories if they do not exist."""
    for folder in (
        DATA_DIR,
        RAW_IMAGES_DIR,
        RAW_MASKS_DIR,
        ARTIFACTS_DIR,
        MODELS_DIR,
        EXPORTS_DIR,
        FIGURES_600DPI_DIR,
    ):
        folder.mkdir(parents=True, exist_ok=True)
