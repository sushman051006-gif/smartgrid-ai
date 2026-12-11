"""
Preprocessing and stratified consumer-level splitting for SmartGrid AI.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split

from ml.features import MIN_VALID_DAYS, WINDOW_DAYS, compute_is_scorable, extract_features


def stratified_consumer_split(
    df: pd.DataFrame,
    random_state: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Split unique consumers into 70% train, 15% validation, 15% test sets
    stratified by FLAG before any imputer, scaler, or model fitting.
    """
    if df["CONS_NO"].duplicated().any():
        raise ValueError("Duplicate CONS_NO found before splitting; consumer-level split requires unique IDs.")

    train_df, temp_df = train_test_split(
        df,
        test_size=0.30,
        stratify=df["FLAG"],
        random_state=random_state,
    )
    val_df, test_df = train_test_split(
        temp_df,
        test_size=0.50,
        stratify=temp_df["FLAG"],
        random_state=random_state,
    )
    return (
        train_df.reset_index(drop=True),
        val_df.reset_index(drop=True),
        test_df.reset_index(drop=True),
    )


def prepare_split_features(
    df: pd.DataFrame,
    date_columns: list[str],
    window_days: int = WINDOW_DAYS,
    min_valid_days: int = MIN_VALID_DAYS,
) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    """
    Filter scorable consumers in a split and compute raw (unimputed) features.
    Returns (X_features, y_labels, scorable_indices).
    """
    window_cols = date_columns[-window_days:]
    readings = df[window_cols].to_numpy(dtype=np.float64)
    scorable_mask = compute_is_scorable(readings, min_valid_days=min_valid_days)
    scorable_df = df.loc[scorable_mask].reset_index(drop=True)
    X = extract_features(scorable_df[window_cols], date_columns=window_cols, window_days=window_days)
    y = scorable_df["FLAG"].to_numpy(dtype=int)
    return X, y, scorable_mask


def fit_imputer(X_train: pd.DataFrame) -> SimpleImputer:
    """Fit median imputer on training features only."""
    imputer = SimpleImputer(strategy="median")
    imputer.fit(X_train)
    return imputer
