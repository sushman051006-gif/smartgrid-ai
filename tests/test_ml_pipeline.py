"""Unit tests for SmartGrid AI feature engineering, splitting, and CSV sanitization."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from backend.services.csv_service import sanitize_csv_cell, validate_and_parse_csv
from ml.features import FEATURE_NAMES, compute_is_scorable, extract_features
from ml.preprocess import stratified_consumer_split


def test_feature_order_and_determinism():
    dates = pd.date_range("2026-01-01", periods=90, freq="D").strftime("%Y-%m-%d").tolist()
    row = [10.0 + (i % 5) for i in range(90)]
    df = pd.DataFrame([row], columns=dates)

    f1 = extract_features(df, date_columns=dates)
    f2 = extract_features(df, date_columns=dates)

    assert list(f1.columns) == FEATURE_NAMES
    pd.testing.assert_frame_equal(f1, f2)
    assert np.isclose(f1.loc[0, "missing_fraction"], 0.0)
    assert np.isclose(f1.loc[0, "zero_fraction"], 0.0)


def test_all_zero_and_all_missing_handled_safely():
    dates = pd.date_range("2026-01-01", periods=90, freq="D").strftime("%Y-%m-%d").tolist()
    df = pd.DataFrame(
        [
            [0.0] * 90,
            [np.nan] * 90,
        ],
        columns=dates,
    )
    feats = extract_features(df, date_columns=dates)
    assert np.isclose(feats.loc[0, "zero_fraction"], 1.0)
    assert np.isclose(feats.loc[0, "missing_fraction"], 0.0)
    assert np.isclose(feats.loc[1, "missing_fraction"], 1.0)

    scorable = compute_is_scorable(df.to_numpy(dtype=np.float64), min_valid_days=45)
    assert scorable.tolist() == [True, False]


def test_stratified_consumer_split_is_disjoint():
    n = 100
    df = pd.DataFrame(
        {
            "CONS_NO": [f"C_{i:03d}" for i in range(n)],
            "FLAG": [1] * 10 + [0] * 90,
            "2026-01-01": np.linspace(1.0, 20.0, n),
        }
    )
    train_df, val_df, test_df = stratified_consumer_split(df, random_state=42)
    assert len(train_df) + len(val_df) + len(test_df) == n
    assert set(train_df["CONS_NO"]).isdisjoint(set(val_df["CONS_NO"]))
    assert set(train_df["CONS_NO"]).isdisjoint(set(test_df["CONS_NO"]))
    assert set(val_df["CONS_NO"]).isdisjoint(set(test_df["CONS_NO"]))


def test_csv_validation_rejects_bad_inputs():
    with pytest.raises(ValueError, match="CONS_NO"):
        validate_and_parse_csv(b"ID,2026-01-01\nC1,10.0\n", "bad.csv")

    with pytest.raises(ValueError, match="duplicate"):
        validate_and_parse_csv(b"CONS_NO,2026-01-01\nC1,10.0\nC1,12.0\n", "dup.csv")

    with pytest.raises(ValueError, match="negative"):
        validate_and_parse_csv(b"CONS_NO,2026-01-01\nC1,-5.0\n", "neg.csv")

    with pytest.raises(ValueError, match="non-numeric"):
        validate_and_parse_csv(b"CONS_NO,2026-01-01\nC1,abc\n", "str.csv")


def test_csv_formula_injection_sanitization():
    assert sanitize_csv_cell("=CMD()") == "'=CMD()"
    assert sanitize_csv_cell("+1+1") == "'+1+1"
    assert sanitize_csv_cell("-2") == "'-2"
    assert sanitize_csv_cell("@SUM(A1)") == "'@SUM(A1)"
    assert sanitize_csv_cell("SGCC_001") == "SGCC_001"
