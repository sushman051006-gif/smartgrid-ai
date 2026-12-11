"""
Model evaluation metrics and validation threshold selection for SmartGrid AI.
"""

from __future__ import annotations

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)


def select_best_threshold(y_val: np.ndarray, y_prob_val: np.ndarray) -> tuple[float, float]:
    """Select classification threshold on validation probabilities maximizing F1-score."""
    best_thresh = 0.50
    best_f1 = -1.0
    for thresh in np.arange(0.20, 0.81, 0.02):
        preds = (y_prob_val >= thresh).astype(int)
        score = f1_score(y_val, preds, zero_division=0)
        if score > best_f1:
            best_f1 = float(score)
            best_thresh = float(round(float(thresh), 2))
    return best_thresh, best_f1


def compute_classification_metrics(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    threshold: float = 0.50,
    include_curves: bool = True,
) -> dict:
    """Compute held-out classification metrics and optional downsampled ROC/PR curves."""
    y_pred = (y_prob >= threshold).astype(int)
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = (int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1]))

    metrics: dict = {
        "threshold": float(threshold),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "average_precision": round(float(average_precision_score(y_true, y_prob)), 4),
        "confusion_matrix": {
            "tn": tn,
            "fp": fp,
            "fn": fn,
            "tp": tp,
        },
        "support": {
            "negative": int(np.sum(y_true == 0)),
            "positive": int(np.sum(y_true == 1)),
            "total": int(len(y_true)),
        },
    }

    if include_curves:
        fpr, tpr, _ = roc_curve(y_true, y_prob)
        step_roc = max(1, len(fpr) // 40)
        metrics["roc_curve"] = [
            {"fpr": round(float(x), 4), "tpr": round(float(y), 4)}
            for x, y in zip(fpr[::step_roc], tpr[::step_roc])
        ]

        prec, rec, _ = precision_recall_curve(y_true, y_prob)
        step_pr = max(1, len(prec) // 40)
        metrics["pr_curve"] = [
            {"recall": round(float(r), 4), "precision": round(float(p), 4)}
            for p, r in zip(prec[::step_pr], rec[::step_pr])
        ]

    return metrics
