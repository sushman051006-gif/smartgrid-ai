"""
ML inference and on-demand SHAP explanation service for SmartGrid AI.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
import shap

from ml.features import (
    FEATURE_DESCRIPTIONS,
    FEATURE_NAMES,
    MIN_VALID_DAYS,
    WINDOW_DAYS,
    compute_is_scorable,
    extract_features,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def _resolve_path(env_key: str, default_rel: str) -> Path:
    val = os.getenv(env_key, default_rel)
    p = Path(val)
    return p if p.is_absolute() else PROJECT_ROOT / p


class MLService:
    """Singleton service holding the loaded Random Forest model, imputer, and SHAP explainer."""

    def __init__(self) -> None:
        self.model = None
        self.imputer = None
        self.config: dict[str, Any] = {}
        self.metrics: dict[str, Any] = {}
        self.feature_names: list[str] = list(FEATURE_NAMES)
        self.feature_descriptions: dict[str, str] = dict(FEATURE_DESCRIPTIONS)
        self.explainer: shap.TreeExplainer | None = None
        self.loaded: bool = False

    def load_artifacts(self) -> None:
        model_path = _resolve_path("MODEL_PATH", "models/model.joblib")
        prep_path = _resolve_path("PREPROCESSOR_PATH", "models/preprocessor.joblib")
        config_path = _resolve_path("MODEL_CONFIG_PATH", "models/model_config.json")
        metrics_path = _resolve_path("METRICS_PATH", "models/metrics.json")
        feat_path = PROJECT_ROOT / "models" / "feature_names.json"

        if not (model_path.exists() and prep_path.exists() and config_path.exists()):
            self.loaded = False
            return

        self.model = joblib.load(model_path)
        self.imputer = joblib.load(prep_path)
        self.config = json.loads(config_path.read_text(encoding="utf-8"))
        if metrics_path.exists():
            self.metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
        if feat_path.exists():
            fdata = json.loads(feat_path.read_text(encoding="utf-8"))
            self.feature_names = fdata.get("features", list(FEATURE_NAMES))
            self.feature_descriptions = fdata.get("descriptions", dict(FEATURE_DESCRIPTIONS))

        self.explainer = shap.TreeExplainer(self.model)
        self.loaded = True

    @property
    def model_version(self) -> str:
        return str(self.config.get("model_version", "unknown"))

    @property
    def threshold(self) -> float:
        return float(self.config.get("selected_threshold", 0.50))

    @property
    def window_days(self) -> int:
        return int(self.config.get("observation_window_days", WINDOW_DAYS))

    @property
    def min_valid_days(self) -> int:
        return int(self.config.get("min_valid_days", MIN_VALID_DAYS))

    def score_batch(self, readings_df: pd.DataFrame, date_columns: list[str]) -> list[dict[str, Any]]:
        """
        Score a batch of consumers from their daily readings DataFrame.
        Returns list of dicts with keys: score (int|None), label (str), valid_days (int).
        """
        if not self.loaded or self.model is None or self.imputer is None:
            raise RuntimeError("Model artifacts are not loaded. Run scripts/train.ps1 first.")

        window_cols = date_columns[-self.window_days:]
        mat = readings_df[window_cols].to_numpy(dtype=np.float64)
        valid_counts = np.sum(~np.isnan(mat), axis=1)
        scorable_mask = compute_is_scorable(mat, min_valid_days=self.min_valid_days)

        results: list[dict[str, Any]] = [
            {"score": None, "label": "Unscorable", "valid_days": int(valid_counts[i])}
            for i in range(len(readings_df))
        ]

        if np.any(scorable_mask):
            scorable_df = readings_df.loc[scorable_mask, window_cols]
            X_raw = extract_features(scorable_df, date_columns=window_cols, window_days=self.window_days)
            X_imp = self.imputer.transform(X_raw)
            probs = self.model.predict_proba(X_imp)[:, 1]
            thresh = self.threshold

            scorable_indices = np.where(scorable_mask)[0]
            for idx, prob in zip(scorable_indices, probs):
                score_val = int(round(float(prob) * 100))
                label = "Suspicious" if float(prob) >= thresh else "Not flagged"
                results[idx] = {
                    "score": score_val,
                    "label": label,
                    "valid_days": int(valid_counts[idx]),
                }

        return results

    def explain_row(self, readings_row_df: pd.DataFrame, date_columns: list[str]) -> dict[str, Any]:
        """Compute SHAP TreeExplainer explanation for a single scorable consumer row."""
        if not self.loaded or self.model is None or self.imputer is None or self.explainer is None:
            raise RuntimeError("Model artifacts are not loaded.")

        window_cols = date_columns[-self.window_days:]
        X_raw = extract_features(readings_row_df[window_cols], date_columns=window_cols, window_days=self.window_days)
        X_imp = self.imputer.transform(X_raw)

        raw_shap = self.explainer.shap_values(X_imp)
        if isinstance(raw_shap, list):
            pos_shap = np.asarray(raw_shap[1][0], dtype=np.float64)
            base_val = float(np.asarray(self.explainer.expected_value)[1])
        elif raw_shap.ndim == 3:
            pos_shap = np.asarray(raw_shap[0, :, 1], dtype=np.float64)
            exp_val = np.asarray(self.explainer.expected_value)
            base_val = float(exp_val[1] if exp_val.ndim > 0 else exp_val)
        else:
            pos_shap = np.asarray(raw_shap[0], dtype=np.float64)
            base_val = float(np.asarray(self.explainer.expected_value).ravel()[0])

        prob = float(self.model.predict_proba(X_imp)[0, 1])
        contributions = []
        for i, fname in enumerate(self.feature_names):
            raw_val = X_raw.iloc[0, i]
            contributions.append(
                {
                    "feature": fname,
                    "description": self.feature_descriptions.get(fname, fname),
                    "feature_value": None if pd.isna(raw_val) else round(float(raw_val), 4),
                    "imputed_value": round(float(X_imp[0, i]), 4),
                    "contribution": round(float(pos_shap[i]), 6),
                }
            )

        contributions.sort(key=lambda x: abs(x["contribution"]), reverse=True)
        top_pos = [c for c in contributions if c["contribution"] > 0][:3]
        top_neg = [c for c in contributions if c["contribution"] < 0][:3]

        summary_parts = []
        if top_pos:
            pos_names = ", ".join(f"{c['feature']} ({c['contribution']:+.3f})" for c in top_pos)
            summary_parts.append(f"Risk-increasing factors: {pos_names}.")
        if top_neg:
            neg_names = ", ".join(f"{c['feature']} ({c['contribution']:+.3f})" for c in top_neg)
            summary_parts.append(f"Risk-reducing factors: {neg_names}.")
        summary_parts.append(
            "Note: SHAP explains how this Random Forest model weighted the engineered features; it is not causal proof of theft."
        )

        return {
            "base_value": round(base_val, 6),
            "predicted_probability": round(prob, 6),
            "additivity_diff": round(abs(prob - (base_val + float(np.sum(pos_shap)))), 8),
            "contributions": contributions,
            "plain_language_summary": " ".join(summary_parts),
        }


ml_service = MLService()
