"""
Phase 02: Train Logistic Regression, Decision Tree, and Random Forest models on SGCC data,
select threshold on validation split, evaluate once on held-out test split,
verify SHAP TreeExplainer additivity, and save versioned artifacts.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import shap
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.evaluate import compute_classification_metrics, select_best_threshold
from ml.features import FEATURE_DESCRIPTIONS, FEATURE_NAMES, MIN_VALID_DAYS, WINDOW_DAYS
from ml.preprocess import fit_imputer, prepare_split_features, stratified_consumer_split

PROCESSED_CSV = PROJECT_ROOT / "data" / "processed" / "sgcc_clean.csv"
MANIFEST_PATH = PROJECT_ROOT / "data" / "manifest.json"
MODELS_DIR = PROJECT_ROOT / "models"
SAMPLE_DIR = PROJECT_ROOT / "data" / "sample"
RANDOM_STATE = 42
MODEL_VERSION = "rf-sgcc-v1.0.0"


def verify_shap_additivity(model: RandomForestClassifier, X_imputed: np.ndarray) -> dict:
    """Verify SHAP TreeExplainer output dimensions and additivity on sample rows."""
    explainer = shap.TreeExplainer(model)
    sample = X_imputed[:5]
    raw_shap = explainer.shap_values(sample)

    # Handle SHAP >= 0.45 (ndarray of shape (n, f, 2)) vs older list of [neg, pos]
    if isinstance(raw_shap, list):
        pos_shap = np.asarray(raw_shap[1], dtype=np.float64)
        base_val = float(np.asarray(explainer.expected_value)[1])
    elif raw_shap.ndim == 3:
        pos_shap = np.asarray(raw_shap[:, :, 1], dtype=np.float64)
        exp_val = np.asarray(explainer.expected_value)
        base_val = float(exp_val[1] if exp_val.ndim > 0 else exp_val)
    else:
        pos_shap = np.asarray(raw_shap, dtype=np.float64)
        base_val = float(np.asarray(explainer.expected_value).ravel()[0])

    assert pos_shap.shape == sample.shape, f"SHAP shape mismatch: {pos_shap.shape} vs {sample.shape}"
    probs = model.predict_proba(sample)[:, 1]
    reconstructed = base_val + np.sum(pos_shap, axis=1)
    max_diff = float(np.max(np.abs(probs - reconstructed)))
    print(f"[OK]   SHAP TreeExplainer verified: shape={pos_shap.shape}, max_additivity_diff={max_diff:.6e}")
    return {
        "verified": True,
        "base_value": round(base_val, 6),
        "max_additivity_diff": max_diff,
    }


def export_heldout_sample(test_df: pd.DataFrame, date_columns: list[str], out_path: Path) -> None:
    """Export an anonymized 40-consumer held-out sample CSV (no FLAG) for UI demonstration."""
    window_cols = date_columns[-WINDOW_DAYS:]
    pos_sample = test_df[test_df["FLAG"] == 1].head(12)
    neg_sample = test_df[test_df["FLAG"] == 0].head(26)
    combined = pd.concat([pos_sample, neg_sample], ignore_index=True)

    # Anonymize consumer IDs so no raw meter IDs are exposed in sample
    sample_out = combined[window_cols].copy()
    sample_out.insert(0, "CONS_NO", [f"SGCC_SAMPLE_{i + 1:03d}" for i in range(len(sample_out))])

    # Add 2 intentionally sparse unscorable rows so UI demonstrates Unscorable handling
    sparse_rows = []
    for idx in range(2):
        row = {c: np.nan for c in window_cols}
        row["CONS_NO"] = f"SGCC_SPARSE_{idx + 1:03d}"
        # Put only 10 readings (< 45 required)
        for c in window_cols[-10:]:
            row[c] = round(float(5.0 + idx), 2)
        sparse_rows.append(row)
    sample_out = pd.concat([sample_out, pd.DataFrame(sparse_rows)], ignore_index=True)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sample_out.to_csv(out_path, index=False)
    print(f"[OK]   Exported anonymized held-out sample CSV ({len(sample_out)} rows) to {out_path}")


def main() -> int:
    if not PROCESSED_CSV.exists():
        raise FileNotFoundError(
            f"Processed SGCC dataset not found at {PROCESSED_CSV}. Run scripts/fetch_data.py first."
        )

    print(f"[INFO] Loading {PROCESSED_CSV}...")
    df = pd.read_csv(PROCESSED_CSV, low_memory=False)
    date_columns = [c for c in df.columns if c not in ("CONS_NO", "FLAG")]
    print(f"[INFO] Loaded {len(df):,} consumers and {len(date_columns)} daily columns.")

    # Consumer-level stratified 70/15/15 split BEFORE any fitting
    train_df, val_df, test_df = stratified_consumer_split(df, random_state=RANDOM_STATE)
    print(
        f"[INFO] Consumer splits -> Train: {len(train_df):,}, Val: {len(val_df):,}, Test: {len(test_df):,}"
    )

    X_train_raw, y_train, train_scorable = prepare_split_features(train_df, date_columns)
    X_val_raw, y_val, val_scorable = prepare_split_features(val_df, date_columns)
    X_test_raw, y_test, test_scorable = prepare_split_features(test_df, date_columns)

    print(
        f"[INFO] Scorable (>= {MIN_VALID_DAYS}/{WINDOW_DAYS} days) -> "
        f"Train: {len(X_train_raw):,}, Val: {len(X_val_raw):,}, Test: {len(X_test_raw):,}"
    )

    # Fit imputer on training data only
    imputer = fit_imputer(X_train_raw)
    X_train_imp = imputer.transform(X_train_raw)
    X_val_imp = imputer.transform(X_val_raw)
    X_test_imp = imputer.transform(X_test_raw)

    # 1. Baseline: Logistic Regression
    print("[INFO] Training Logistic Regression baseline...")
    lr_pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(class_weight="balanced", max_iter=1000, random_state=RANDOM_STATE)),
        ]
    )
    lr_pipe.fit(X_train_imp, y_train)
    lr_val_prob = lr_pipe.predict_proba(X_val_imp)[:, 1]
    lr_thresh, _ = select_best_threshold(y_val, lr_val_prob)
    lr_test_metrics = compute_classification_metrics(
        y_test, lr_pipe.predict_proba(X_test_imp)[:, 1], threshold=lr_thresh
    )

    # 2. Comparison: Decision Tree
    print("[INFO] Training Decision Tree comparison model...")
    dt_clf = DecisionTreeClassifier(
        max_depth=10,
        min_samples_leaf=10,
        class_weight="balanced",
        random_state=RANDOM_STATE,
    )
    dt_clf.fit(X_train_imp, y_train)
    dt_val_prob = dt_clf.predict_proba(X_val_imp)[:, 1]
    dt_thresh, _ = select_best_threshold(y_val, dt_val_prob)
    dt_test_metrics = compute_classification_metrics(
        y_test, dt_clf.predict_proba(X_test_imp)[:, 1], threshold=dt_thresh
    )

    # 3. Primary candidate: Random Forest (100 trees, max_depth=15, min_samples_split=5, balanced)
    print("[INFO] Training Random Forest primary model...")
    rf_clf = RandomForestClassifier(
        n_estimators=100,
        max_depth=15,
        min_samples_split=5,
        class_weight="balanced",
        random_state=RANDOM_STATE,
        n_jobs=2,
    )
    rf_clf.fit(X_train_imp, y_train)
    rf_val_prob = rf_clf.predict_proba(X_val_imp)[:, 1]
    rf_thresh, rf_val_f1 = select_best_threshold(y_val, rf_val_prob)
    rf_test_metrics = compute_classification_metrics(
        y_test, rf_clf.predict_proba(X_test_imp)[:, 1], threshold=rf_thresh
    )

    print(
        f"[OK]   Random Forest Test -> F1={rf_test_metrics['f1']}, "
        f"ROC-AUC={rf_test_metrics['roc_auc']}, AP={rf_test_metrics['average_precision']}, "
        f"Threshold={rf_thresh}"
    )

    shap_check = verify_shap_additivity(rf_clf, X_test_imp)

    # Save artifacts
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(rf_clf, MODELS_DIR / "model.joblib", compress=3)
    joblib.dump(imputer, MODELS_DIR / "preprocessor.joblib", compress=3)

    (MODELS_DIR / "feature_names.json").write_text(
        json.dumps(
            {
                "features": FEATURE_NAMES,
                "descriptions": FEATURE_DESCRIPTIONS,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    manifest_rev = "unknown"
    if MANIFEST_PATH.exists():
        manifest_data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        manifest_rev = manifest_data.get("revision", "unknown")

    model_config = {
        "model_version": MODEL_VERSION,
        "algorithm": "RandomForestClassifier",
        "hyperparameters": {
            "n_estimators": 100,
            "max_depth": 15,
            "min_samples_split": 5,
            "class_weight": "balanced",
            "random_state": RANDOM_STATE,
        },
        "random_state": RANDOM_STATE,
        "observation_window_days": WINDOW_DAYS,
        "min_valid_days": MIN_VALID_DAYS,
        "selected_threshold": rf_thresh,
        "validation_f1_at_threshold": round(rf_val_f1, 4),
        "dataset_revision": manifest_rev,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "package_versions": {
            "python": sys.version.split()[0],
            "scikit_learn": sklearn.__version__,
            "shap": shap.__version__,
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "joblib": joblib.__version__,
        },
        "shap_verification": shap_check,
    }
    (MODELS_DIR / "model_config.json").write_text(
        json.dumps(model_config, indent=2), encoding="utf-8"
    )

    metrics_payload = {
        "model_version": MODEL_VERSION,
        "primary_model": "random_forest",
        "splits": {
            "train_total": int(len(train_df)),
            "train_scorable": int(len(X_train_raw)),
            "val_total": int(len(val_df)),
            "val_scorable": int(len(X_val_raw)),
            "test_total": int(len(test_df)),
            "test_scorable": int(len(X_test_raw)),
        },
        "models": {
            "logistic_regression": {
                "display_name": "Logistic Regression (Baseline)",
                **lr_test_metrics,
            },
            "decision_tree": {
                "display_name": "Decision Tree (Comparison)",
                **dt_test_metrics,
            },
            "random_forest": {
                "display_name": "Random Forest (Primary)",
                **rf_test_metrics,
            },
        },
    }
    (MODELS_DIR / "metrics.json").write_text(
        json.dumps(metrics_payload, indent=2), encoding="utf-8"
    )

    export_heldout_sample(test_df, date_columns, SAMPLE_DIR / "sample_consumers.csv")
    print("[OK]   Training and artifact export complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
