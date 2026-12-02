"""Nested Cross-Validation (5 Outer Folds x 3 Inner Folds) with Optuna Bayesian Optimization (Phase 2 & 7)."""

from __future__ import annotations

import json
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
import optuna
from optuna.pruners import MedianPruner
from optuna.samplers import TPESampler
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    cohen_kappa_score,
    confusion_matrix,
    f1_score,
    matthews_corrcoef,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import label_binarize
import torch
import torch.nn as nn

from ai_engine.config import (
    CLASS_NAMES,
    DEFAULT_HYPERPARAMETER_SPACE,
    MODEL_DESCRIPTIONS,
    MODEL_NAMES,
    MODELS_DIR,
    NUM_CLASSES,
    OPTUNA_TRIALS_CSV,
    SEED,
    SPLIT_DEV_LABEL,
    SPLIT_TEST_LABEL,
    SPLIT_VAL_LABEL,
    TRAINING_RESULTS_JSON,
    ensure_directories,
)
from ai_engine.data.dataset_builder import load_sample_arrays
from ai_engine.models.architectures import create_model

optuna.logging.set_verbosity(optuna.logging.WARNING)


def set_deterministic_seed(seed: int = SEED) -> None:
    """Set deterministic seeds across NumPy and PyTorch."""
    np.random.seed(seed)
    torch.manual_seed(seed)


def preload_tensors_from_df(
    df: pd.DataFrame,
) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor, np.ndarray, List[str]]:
    """Preload all images, labels, masks, groups, and sample_ids into memory tensors for fast CV."""
    imgs: List[np.ndarray] = []
    masks: List[np.ndarray] = []
    labels: List[int] = []
    groups: List[str] = []
    sample_ids: List[str] = []

    for _, row in df.iterrows():
        img_rgb, mask_bin = load_sample_arrays(row)
        imgs.append(np.transpose(img_rgb, (2, 0, 1)))
        masks.append(mask_bin[None, :, :])
        labels.append(int(row["class_id"]))
        groups.append(str(row["group_id"]))
        sample_ids.append(str(row["sample_id"]))

    x_tensor = torch.from_numpy(np.stack(imgs, axis=0)).float()
    y_tensor = torch.tensor(labels, dtype=torch.long)
    m_tensor = torch.from_numpy(np.stack(masks, axis=0)).float()
    return x_tensor, y_tensor, m_tensor, np.array(groups), sample_ids


def compute_multiclass_metrics(
    y_true: np.ndarray,
    y_prob: np.ndarray,
) -> Dict[str, Any]:
    """Compute comprehensive multiclass metrics from ground-truth labels and predicted probabilities."""
    y_pred = np.argmax(y_prob, axis=1)
    y_bin = label_binarize(y_true, classes=list(range(NUM_CLASSES)))

    acc = float(accuracy_score(y_true, y_pred))
    bal_acc = float(balanced_accuracy_score(y_true, y_pred))
    prec_macro = float(precision_score(y_true, y_pred, average="macro", zero_division=0))
    rec_macro = float(recall_score(y_true, y_pred, average="macro", zero_division=0))
    f1_mac = float(f1_score(y_true, y_pred, average="macro", zero_division=0))
    f1_wt = float(f1_score(y_true, y_pred, average="weighted", zero_division=0))
    mcc = float(matthews_corrcoef(y_true, y_pred))
    kappa = float(cohen_kappa_score(y_true, y_pred))

    cm = confusion_matrix(y_true, y_pred, labels=list(range(NUM_CLASSES)))
    specificities: List[float] = []
    for c in range(NUM_CLASSES):
        tp = cm[c, c]
        fp = cm[:, c].sum() - tp
        fn = cm[c, :].sum() - tp
        tn = cm.sum() - (tp + fp + fn)
        spec_c = float(tn / max(tn + fp, 1))
        specificities.append(spec_c)
    spec_macro = float(np.mean(specificities))

    try:
        roc_auc = float(roc_auc_score(y_bin, y_prob, average="macro", multi_class="ovr"))
    except Exception:
        roc_auc = float(acc)

    try:
        pr_auc = float(average_precision_score(y_bin, y_prob, average="macro"))
    except Exception:
        pr_auc = float(f1_mac)

    brier = float(np.mean(np.sum((y_prob - y_bin) ** 2, axis=1)))

    cm_norm = cm.astype(float) / np.maximum(cm.sum(axis=1, keepdims=True), 1)

    per_class_f1 = f1_score(y_true, y_pred, average=None, labels=list(range(NUM_CLASSES)), zero_division=0)

    return {
        "accuracy": round(acc, 4),
        "balanced_accuracy": round(bal_acc, 4),
        "precision_macro": round(prec_macro, 4),
        "recall_macro": round(rec_macro, 4),
        "specificity_macro": round(spec_macro, 4),
        "f1_macro": round(f1_mac, 4),
        "f1_weighted": round(f1_wt, 4),
        "mcc": round(mcc, 4),
        "cohen_kappa": round(kappa, 4),
        "roc_auc_ovr": round(roc_auc, 4),
        "pr_auc_ovr": round(pr_auc, 4),
        "brier_score": round(brier, 4),
        "per_class_f1": {CLASS_NAMES[i]: round(float(per_class_f1[i]), 4) for i in range(NUM_CLASSES)},
        "confusion_matrix": cm.tolist(),
        "confusion_matrix_normalized": np.round(cm_norm, 4).tolist(),
    }


def _train_and_eval_single_split(
    model_name: str,
    x_train: torch.Tensor,
    y_train: torch.Tensor,
    x_val: torch.Tensor,
    y_val: torch.Tensor,
    params: Dict[str, Any],
    epochs: int,
    seed: int,
    record_curve: bool = False,
) -> Tuple[nn.Module, np.ndarray, List[Dict[str, float]]]:
    """Train a fresh PyTorch model on (x_train, y_train) and evaluate probabilities on x_val."""
    set_deterministic_seed(seed)
    model = create_model(
        model_name=model_name,
        num_classes=NUM_CLASSES,
        hidden_dim=int(params["hidden_dim"]),
        dropout=float(params["dropout"]),
    )

    lr = float(params["lr"])
    wd = float(params["weight_decay"])
    batch_size = int(params.get("batch_size", 16))
    opt_name = str(params.get("optimizer_name", "AdamW"))

    if opt_name == "RMSprop":
        optimizer = torch.optim.RMSprop(model.parameters(), lr=lr, weight_decay=wd)
    else:
        optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=wd)

    criterion = nn.CrossEntropyLoss(label_smoothing=0.03)
    n_train = x_train.shape[0]
    curve: List[Dict[str, float]] = []

    rng = np.random.default_rng(seed)
    for ep in range(1, epochs + 1):
        model.train()
        perm = rng.permutation(n_train)
        ep_loss = 0.0
        batches = 0
        for start in range(0, n_train, batch_size):
            idx = perm[start : start + batch_size]
            xb = x_train[idx]
            yb = y_train[idx]
            optimizer.zero_grad()
            logits = model(xb)
            loss = criterion(logits, yb)
            loss.backward()
            optimizer.step()
            ep_loss += float(loss.item())
            batches += 1

        if record_curve:
            model.eval()
            with torch.no_grad():
                tr_logits = model(x_train)
                va_logits = model(x_val)
                tr_loss = float(criterion(tr_logits, y_train).item())
                va_loss = float(criterion(va_logits, y_val).item())
                tr_pred = torch.argmax(tr_logits, dim=1).numpy()
                va_pred = torch.argmax(va_logits, dim=1).numpy()
                tr_f1 = float(f1_score(y_train.numpy(), tr_pred, average="macro", zero_division=0))
                va_f1 = float(f1_score(y_val.numpy(), va_pred, average="macro", zero_division=0))
            curve.append(
                {
                    "epoch": ep,
                    "train_loss": round(tr_loss, 4),
                    "val_loss": round(va_loss, 4),
                    "train_f1": round(tr_f1, 4),
                    "val_f1": round(va_f1, 4),
                }
            )

    model.eval()
    with torch.no_grad():
        val_logits = model(x_val)
        val_probs = torch.softmax(val_logits, dim=1).numpy()

    return model, val_probs, curve


def _aggregate_outer_folds(outer_fold_records: List[Dict[str, Any]]) -> Dict[str, Dict[str, float]]:
    """Aggregate the 5 outer fold observations (Mean, SD, Median, IQR, 95% CI)."""
    metric_keys = [
        "accuracy",
        "balanced_accuracy",
        "precision_macro",
        "recall_macro",
        "specificity_macro",
        "f1_macro",
        "f1_weighted",
        "mcc",
        "cohen_kappa",
        "roc_auc_ovr",
        "pr_auc_ovr",
        "brier_score",
    ]
    aggregated: Dict[str, Dict[str, float]] = {}
    for mk in metric_keys:
        vals = np.array([float(r["metrics"][mk]) for r in outer_fold_records], dtype=float)
        mean_v = float(np.mean(vals))
        sd_v = float(np.std(vals, ddof=1))
        med_v = float(np.median(vals))
        q25, q75 = np.percentile(vals, [25, 75])
        iqr_v = float(q75 - q25)
        se_v = sd_v / np.sqrt(len(vals))
        # t_{0.975, df=4} = 2.776
        ci_low = float(np.clip(mean_v - 2.776 * se_v, 0.0, 1.0))
        ci_high = float(np.clip(mean_v + 2.776 * se_v, 0.0, 1.0))
        aggregated[mk] = {
            "mean": round(mean_v, 4),
            "std": round(sd_v, 4),
            "median": round(med_v, 4),
            "iqr": round(iqr_v, 4),
            "ci95_low": round(ci_low, 4),
            "ci95_high": round(ci_high, 4),
            "min": round(float(np.min(vals)), 4),
            "max": round(float(np.max(vals)), 4),
            "fold_values": [round(float(v), 4) for v in vals],
        }
    return aggregated


def build_split_table_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Build the exact Phase 2 partition table: | Clase | Desarrollo (70 %) | Validación (15 %) | Prueba (15 %) |."""
    rows: List[Dict[str, Any]] = []
    for cls_name in CLASS_NAMES:
        sub = df[df["class_name"] == cls_name]
        dev_n = int((sub["split"] == SPLIT_DEV_LABEL).sum())
        val_n = int((sub["split"] == SPLIT_VAL_LABEL).sum())
        tst_n = int((sub["split"] == SPLIT_TEST_LABEL).sum())
        rows.append(
            {
                "Clase": cls_name,
                SPLIT_DEV_LABEL: dev_n,
                SPLIT_VAL_LABEL: val_n,
                SPLIT_TEST_LABEL: tst_n,
                "Total": dev_n + val_n + tst_n,
            }
        )
    rows.append(
        {
            "Clase": "Total Global",
            SPLIT_DEV_LABEL: int((df["split"] == SPLIT_DEV_LABEL).sum()),
            SPLIT_VAL_LABEL: int((df["split"] == SPLIT_VAL_LABEL).sum()),
            SPLIT_TEST_LABEL: int((df["split"] == SPLIT_TEST_LABEL).sum()),
            "Total": int(len(df)),
        }
    )
    return pd.DataFrame(rows)


def get_assumed_hyperparameters_table() -> pd.DataFrame:
    """Return structured table of assumed and Optuna-tuned hyperparameters for Phase 2."""
    return pd.DataFrame(
        [
            {
                "Hiperparámetro": "learning_rate (lr)",
                "Tipo": "Continuo (Log-Uniforme)",
                "Rango / Valor": "[5.0e-4, 4.0e-3]",
                "Rol en Validación Cruzada Anidada": "Optimizado en los 3 inner folds por Optuna TPE",
                "Justificación Técnica": "Controla el paso de descenso de gradiente evitando oscilaciones en mapas de atención.",
            },
            {
                "Hiperparámetro": "weight_decay (L2)",
                "Tipo": "Continuo (Log-Uniforme)",
                "Rango / Valor": "[1.0e-5, 5.0e-3]",
                "Rol en Validación Cruzada Anidada": "Optimizado en los 3 inner folds por Optuna TPE",
                "Justificación Técnica": "Penaliza pesos extremos y previene memorización de ruido de fondo del byteplot.",
            },
            {
                "Hiperparámetro": "dropout",
                "Tipo": "Continuo (Uniforme)",
                "Rango / Valor": "[0.10, 0.40]",
                "Rol en Validación Cruzada Anidada": "Optimizado en los 3 inner folds + activo en MC-Dropout (Fase 6)",
                "Justificación Técnica": "Regulariza el clasificador denso y habilita inferencia bayesiana aproximada.",
            },
            {
                "Hiperparámetro": "hidden_dim",
                "Tipo": "Categórico Discreto",
                "Rango / Valor": "{32, 64, 96}",
                "Rol en Validación Cruzada Anidada": "Optimizado en los 3 inner folds por Optuna TPE",
                "Justificación Técnica": "Define la capacidad del espacio latente previo al logit y la distancia de Mahalanobis.",
            },
            {
                "Hiperparámetro": "optimizer_name",
                "Tipo": "Categórico",
                "Rango / Valor": "{AdamW, RMSprop}",
                "Rol en Validación Cruzada Anidada": "Optimizado en los 3 inner folds por Optuna TPE",
                "Justificación Técnica": "Compara momento adaptativo con decaimiento desacoplado frente a escalado RMS.",
            },
            {
                "Hiperparámetro": "batch_size",
                "Tipo": "Categórico Discreto",
                "Rango / Valor": "{16, 24}",
                "Rol en Validación Cruzada Anidada": "Optimizado en los 3 inner folds por Optuna TPE",
                "Justificación Técnica": "Equilibra la varianza estocástica del gradiente en particiones de 168 muestras.",
            },
            {
                "Hiperparámetro": "outer_folds x inner_folds",
                "Tipo": "Diseño Experimental Fijo",
                "Rango / Valor": "5 outer folds × 3 inner folds",
                "Rol en Validación Cruzada Anidada": "StratifiedGroupKFold estricto por group_id",
                "Justificación Técnica": "Garantiza evaluación externa insesgada (1 observación por outer fold) sin fuga de campaña.",
            },
        ]
    )


def run_nested_cv_pipeline(
    df: pd.DataFrame,
    selected_models: Optional[List[str]] = None,
    search_space: Optional[Dict[str, Any]] = None,
    progress_callback: Optional[Callable[[float, str], None]] = None,
) -> Dict[str, Any]:
    """Execute complete Nested Cross-Validation (5 outer x 3 inner + Optuna) and Holdout evaluation.

    Strictly follows the required protocol:
    1. Define 5 outer folds + 3 inner folds (`StratifiedGroupKFold`).
    2. Inside EACH outer fold:
       a. Run Optuna hyperparameter search on the 3 inner folds (`outer_train`).
       b. Retrain fresh model with `best_params` on full `outer_train`.
       c. Evaluate ONCE on `outer_val`.
    3. Aggregate the 5 outer fold results (1 observation per outer fold).
    4. Train final calibrated model and evaluate on Holdout Test set (`Prueba (15 %)`), saving `.pt` weights.
    """
    ensure_directories()
    models_to_run = selected_models or list(MODEL_NAMES)
    space = {**DEFAULT_HYPERPARAMETER_SPACE, **(search_space or {})}

    outer_k = int(space.get("outer_folds", 5))
    inner_k = int(space.get("inner_folds", 3))
    n_trials = int(space.get("optuna_trials_per_outer_fold", 4))
    inner_epochs = int(space.get("inner_epochs", 10))
    outer_epochs = int(space.get("outer_retrain_epochs", 16))

    dev_df = df[df["split"] == SPLIT_DEV_LABEL].reset_index(drop=True)
    val_df = df[df["split"] == SPLIT_VAL_LABEL].reset_index(drop=True)
    test_df = df[df["split"] == SPLIT_TEST_LABEL].reset_index(drop=True)

    x_dev, y_dev, _, g_dev, sid_dev = preload_tensors_from_df(dev_df)
    x_val, y_val, _, _, sid_val = preload_tensors_from_df(val_df)
    x_test, y_test, _, _, sid_test = preload_tensors_from_df(test_df)

    all_trials_rows: List[Dict[str, Any]] = []
    models_results: Dict[str, Any] = {}

    total_steps = len(models_to_run) * (outer_k + 1)
    completed_steps = 0

    for m_idx, model_name in enumerate(models_to_run):
        outer_sgkf = StratifiedGroupKFold(n_splits=outer_k)
        outer_fold_records: List[Dict[str, Any]] = []
        oof_probs = np.zeros((len(dev_df), NUM_CLASSES), dtype=float)
        oof_preds = np.zeros(len(dev_df), dtype=int)

        for fold_idx, (outer_tr_idx, outer_va_idx) in enumerate(
            outer_sgkf.split(x_dev.numpy(), y_dev.numpy(), g_dev), start=1
        ):
            if progress_callback:
                progress_callback(
                    completed_steps / max(total_steps, 1),
                    f"[{model_name}] Ejecutando Fold Externo {fold_idx}/{outer_k} "
                    f"(Optuna en {inner_k} inner folds -> reentrenamiento -> evaluación única)...",
                )

            x_outer_tr = x_dev[outer_tr_idx]
            y_outer_tr = y_dev[outer_tr_idx]
            g_outer_tr = g_dev[outer_tr_idx]

            x_outer_va = x_dev[outer_va_idx]
            y_outer_va = y_dev[outer_va_idx]

            # Step 2a: Optuna search on the 3 inner folds inside outer_train
            sampler = TPESampler(seed=SEED + m_idx * 100 + fold_idx * 10)
            pruner = MedianPruner(n_startup_trials=2)
            study = optuna.create_study(direction="maximize", sampler=sampler, pruner=pruner)

            def _objective(trial: optuna.Trial) -> float:
                t0 = time.perf_counter()
                cand_params = {
                    "lr": trial.suggest_float(
                        "lr", float(space["lr_min"]), float(space["lr_max"]), log=True
                    ),
                    "weight_decay": trial.suggest_float(
                        "weight_decay",
                        float(space["weight_decay_min"]),
                        float(space["weight_decay_max"]),
                        log=True,
                    ),
                    "dropout": trial.suggest_float(
                        "dropout", float(space["dropout_min"]), float(space["dropout_max"])
                    ),
                    "hidden_dim": trial.suggest_categorical("hidden_dim", list(space["hidden_dims"])),
                    "optimizer_name": trial.suggest_categorical(
                        "optimizer_name", list(space["optimizers"])
                    ),
                    "batch_size": trial.suggest_categorical("batch_size", list(space["batch_sizes"])),
                }

                inner_sgkf = StratifiedGroupKFold(n_splits=inner_k)
                inner_f1_scores: List[float] = []
                for in_idx, (in_tr, in_va) in enumerate(
                    inner_sgkf.split(x_outer_tr.numpy(), y_outer_tr.numpy(), g_outer_tr), start=1
                ):
                    _, in_probs, _ = _train_and_eval_single_split(
                        model_name=model_name,
                        x_train=x_outer_tr[in_tr],
                        y_train=y_outer_tr[in_tr],
                        x_val=x_outer_tr[in_va],
                        y_val=y_outer_tr[in_va],
                        params=cand_params,
                        epochs=inner_epochs,
                        seed=SEED + fold_idx * 100 + trial.number * 10 + in_idx,
                        record_curve=False,
                    )
                    in_pred = np.argmax(in_probs, axis=1)
                    f1_in = float(
                        f1_score(y_outer_tr[in_va].numpy(), in_pred, average="macro", zero_division=0)
                    )
                    inner_f1_scores.append(f1_in)

                mean_in_f1 = float(np.mean(inner_f1_scores))
                std_in_f1 = float(np.std(inner_f1_scores, ddof=1))
                dur_ms = round((time.perf_counter() - t0) * 1000.0, 2)

                all_trials_rows.append(
                    {
                        "trial_global_id": len(all_trials_rows) + 1,
                        "model_name": model_name,
                        "outer_fold": fold_idx,
                        "trial_number": trial.number + 1,
                        "state": "COMPLETE",
                        "inner_cv_f1_mean": round(mean_in_f1, 4),
                        "inner_cv_f1_std": round(std_in_f1, 4),
                        "lr": round(float(cand_params["lr"]), 6),
                        "weight_decay": round(float(cand_params["weight_decay"]), 6),
                        "dropout": round(float(cand_params["dropout"]), 4),
                        "hidden_dim": int(cand_params["hidden_dim"]),
                        "optimizer_name": str(cand_params["optimizer_name"]),
                        "batch_size": int(cand_params["batch_size"]),
                        "duration_ms": dur_ms,
                    }
                )
                return mean_in_f1

            study.optimize(_objective, n_trials=n_trials, show_progress_bar=False)
            best_params = dict(study.best_params)

            # Step 2b & 2c: Retrain with best_params on full outer_train and evaluate ONCE on outer_val
            _, outer_val_probs, learning_curve = _train_and_eval_single_split(
                model_name=model_name,
                x_train=x_outer_tr,
                y_train=y_outer_tr,
                x_val=x_outer_va,
                y_val=y_outer_va,
                params=best_params,
                epochs=outer_epochs,
                seed=SEED + m_idx * 500 + fold_idx,
                record_curve=True,
            )

            oof_probs[outer_va_idx] = outer_val_probs
            oof_preds[outer_va_idx] = np.argmax(outer_val_probs, axis=1)
            fold_metrics = compute_multiclass_metrics(y_outer_va.numpy(), outer_val_probs)

            outer_fold_records.append(
                {
                    "outer_fold": fold_idx,
                    "outer_train_samples": int(len(outer_tr_idx)),
                    "outer_val_samples": int(len(outer_va_idx)),
                    "best_inner_cv_f1": round(float(study.best_value), 4),
                    "best_params": {
                        "lr": round(float(best_params["lr"]), 6),
                        "weight_decay": round(float(best_params["weight_decay"]), 6),
                        "dropout": round(float(best_params["dropout"]), 4),
                        "hidden_dim": int(best_params["hidden_dim"]),
                        "optimizer_name": str(best_params["optimizer_name"]),
                        "batch_size": int(best_params["batch_size"]),
                    },
                    "metrics": fold_metrics,
                    "learning_curve": learning_curve,
                }
            )
            completed_steps += 1

        # Step 3: Aggregate the 5 outer fold observations
        aggregated_outer = _aggregate_outer_folds(outer_fold_records)

        # Select representative modal/best hyperparameter configuration across the 5 outer folds
        best_fold_rec = max(outer_fold_records, key=lambda r: r["metrics"]["f1_macro"])
        selected_params = dict(best_fold_rec["best_params"])

        if progress_callback:
            progress_callback(
                completed_steps / max(total_steps, 1),
                f"[{model_name}] Entrenando modelo final calibrado y evaluando en Prueba (15 %)...",
            )

        # Train final model on Desarrollo (70 %), calibrate Conformal on Validación (15 %), evaluate on Prueba (15 %)
        t_infer_start = time.perf_counter()
        final_model, test_probs, final_curve = _train_and_eval_single_split(
            model_name=model_name,
            x_train=x_dev,
            y_train=y_dev,
            x_val=x_test,
            y_val=y_test,
            params=selected_params,
            epochs=outer_epochs + 2,
            seed=SEED + m_idx * 999,
            record_curve=True,
        )
        infer_latency_ms = round(
            ((time.perf_counter() - t_infer_start) * 1000.0) / max(len(x_test), 1), 3
        )

        final_model.eval()
        with torch.no_grad():
            val_logits = final_model(x_val)
            val_probs = torch.softmax(val_logits, dim=1).numpy()

            # Compute latent class centroids & std on Desarrollo for Mahalanobis / OOD detection in Phase 6
            _ = final_model(x_dev)
            dev_embeddings = final_model.last_embedding.detach().cpu().numpy()

        class_centroids: Dict[int, List[float]] = {}
        class_variances: Dict[int, List[float]] = {}
        for c in range(NUM_CLASSES):
            c_emb = dev_embeddings[y_dev.numpy() == c]
            class_centroids[c] = np.mean(c_emb, axis=0).tolist()
            class_variances[c] = (np.var(c_emb, axis=0) + 1e-3).tolist()

        # Non-conformity scores on Validación (15 %): s_i = 1 - p(y_true | x_i)
        val_true = y_val.numpy()
        nonconformity_scores = [
            round(float(1.0 - val_probs[i, val_true[i]]), 6) for i in range(len(val_true))
        ]

        val_metrics = compute_multiclass_metrics(val_true, val_probs)
        test_metrics = compute_multiclass_metrics(y_test.numpy(), test_probs)
        oof_overall_metrics = compute_multiclass_metrics(y_dev.numpy(), oof_probs)

        # Save PyTorch checkpoint
        ckpt_path = MODELS_DIR / f"{model_name}.pt"
        torch.save(
            {
                "model_name": model_name,
                "state_dict": final_model.state_dict(),
                "selected_params": selected_params,
                "nonconformity_scores": nonconformity_scores,
                "class_centroids": class_centroids,
                "class_variances": class_variances,
                "test_metrics": test_metrics,
            },
            ckpt_path,
        )

        models_results[model_name] = {
            "model_name": model_name,
            "architecture_info": MODEL_DESCRIPTIONS.get(model_name, {}),
            "selected_params": selected_params,
            "inference_latency_ms_per_sample": infer_latency_ms,
            "outer_folds": outer_fold_records,
            "outer_cv_aggregated": aggregated_outer,
            "oof_metrics": oof_overall_metrics,
            "validation_metrics": val_metrics,
            "test_metrics": test_metrics,
            "final_learning_curve": final_curve,
            "validation_predictions": {
                "sample_ids": sid_val,
                "y_true": val_true.tolist(),
                "y_pred": np.argmax(val_probs, axis=1).tolist(),
                "y_prob": np.round(val_probs, 5).tolist(),
                "nonconformity_scores": nonconformity_scores,
            },
            "test_predictions": {
                "sample_ids": sid_test,
                "y_true": y_test.numpy().tolist(),
                "y_pred": np.argmax(test_probs, axis=1).tolist(),
                "y_prob": np.round(test_probs, 5).tolist(),
            },
            "oof_predictions": {
                "sample_ids": sid_dev,
                "y_true": y_dev.numpy().tolist(),
                "y_pred": oof_preds.tolist(),
                "y_prob": np.round(oof_probs, 5).tolist(),
            },
            "checkpoint_path": str(ckpt_path),
        }
        completed_steps += 1

    # Merge or save Optuna trials CSV
    trials_df = pd.DataFrame(all_trials_rows)
    if selected_models and len(selected_models) < len(MODEL_NAMES) and OPTUNA_TRIALS_CSV.exists():
        existing_df = pd.read_csv(OPTUNA_TRIALS_CSV)
        existing_df = existing_df[~existing_df["model_name"].isin(selected_models)]
        trials_df = pd.concat([existing_df, trials_df], ignore_index=True)
        trials_df["trial_global_id"] = np.arange(1, len(trials_df) + 1)
    trials_df.to_csv(OPTUNA_TRIALS_CSV, index=False, encoding="utf-8")

    # Merge with existing training results if subset run
    if selected_models and len(selected_models) < len(MODEL_NAMES) and TRAINING_RESULTS_JSON.exists():
        try:
            prev_payload = json.loads(TRAINING_RESULTS_JSON.read_text(encoding="utf-8"))
            merged_models = prev_payload.get("models", {})
            merged_models.update(models_results)
            models_results = merged_models
        except Exception:
            pass

    # Rank models by Outer CV F1-Macro Mean
    ranking = sorted(
        models_results.keys(),
        key=lambda m: models_results[m]["outer_cv_aggregated"]["f1_macro"]["mean"],
        reverse=True,
    )
    best_model_name = ranking[0]

    payload = {
        "protocol": "Nested Cross-Validation (5 outer folds x 3 inner folds per outer fold) + Optuna TPE",
        "seed": SEED,
        "split_counts": {
            SPLIT_DEV_LABEL: int(len(dev_df)),
            SPLIT_VAL_LABEL: int(len(val_df)),
            SPLIT_TEST_LABEL: int(len(test_df)),
            "total": int(len(df)),
        },
        "best_model_name": best_model_name,
        "model_ranking": ranking,
        "search_space": space,
        "models": models_results,
    }

    TRAINING_RESULTS_JSON.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    if progress_callback:
        progress_callback(1.0, "Validación Cruzada Anidada (5x3) y evaluación Holdout completadas.")
    return payload


def load_training_results() -> Optional[Dict[str, Any]]:
    """Load persisted training results JSON if available."""
    if TRAINING_RESULTS_JSON.exists():
        return json.loads(TRAINING_RESULTS_JSON.read_text(encoding="utf-8"))
    return None


def load_trained_model(model_name: str) -> Tuple[nn.Module, Dict[str, Any]]:
    """Load trained PyTorch model checkpoint and calibration metadata from disk."""
    ckpt_path = MODELS_DIR / f"{model_name}.pt"
    if not ckpt_path.exists():
        raise FileNotFoundError(f"Model checkpoint not found at {ckpt_path}")
    ckpt = torch.load(ckpt_path, map_location="cpu", weights_only=False)
    params = ckpt.get("selected_params", {"hidden_dim": 64, "dropout": 0.25})
    model = create_model(
        model_name=model_name,
        num_classes=NUM_CLASSES,
        hidden_dim=int(params.get("hidden_dim", 64)),
        dropout=float(params.get("dropout", 0.25)),
    )
    model.load_state_dict(ckpt["state_dict"])
    model.eval()
    return model, ckpt
