"""
Shared feature engineering for SmartGrid AI.
Used identically during model training and FastAPI inference.
"""

from __future__ import annotations

from typing import Sequence

import numpy as np
import pandas as pd

WINDOW_DAYS = 90
MIN_VALID_DAYS = 45  # Minimum non-missing days required in the 90-day window to be scorable

FEATURE_NAMES: list[str] = [
    "mean_kwh",
    "min_kwh",
    "max_kwh",
    "std_kwh",
    "cv_kwh",
    "zero_fraction",
    "missing_fraction",
    "slope_kwh",
    "sudden_drop_freq",
    "weekday_mean",
    "weekend_mean",
    "weekday_weekend_ratio",
    "rolling_7d_mean_last",
    "rolling_30d_mean_last",
    "rolling_7d_std_mean",
    "recent_vs_past_ratio",
]

FEATURE_DESCRIPTIONS: dict[str, str] = {
    "mean_kwh": "Average daily electricity consumption (kWh)",
    "min_kwh": "Minimum daily consumption in the 90-day window",
    "max_kwh": "Maximum daily consumption in the 90-day window",
    "std_kwh": "Day-to-day consumption standard deviation",
    "cv_kwh": "Consumption variability relative to the mean (CV)",
    "zero_fraction": "Proportion of valid days with zero kWh reading",
    "missing_fraction": "Proportion of missing readings before imputation",
    "slope_kwh": "Overall 90-day linear trend in daily consumption",
    "sudden_drop_freq": "Frequency of abrupt >50% day-over-day drops",
    "weekday_mean": "Average consumption on weekdays",
    "weekend_mean": "Average consumption on weekends",
    "weekday_weekend_ratio": "Ratio of weekday to weekend consumption",
    "rolling_7d_mean_last": "Average consumption over the most recent 7 days",
    "rolling_30d_mean_last": "Average consumption over the most recent 30 days",
    "rolling_7d_std_mean": "Average 7-day rolling consumption volatility",
    "recent_vs_past_ratio": "Recent 30-day average compared to prior 60 days",
}


def compute_is_scorable(readings: np.ndarray, min_valid_days: int = MIN_VALID_DAYS) -> np.ndarray:
    """Return boolean mask indicating whether each row has sufficient non-missing readings."""
    valid_counts = np.sum(~np.isnan(readings), axis=1)
    return valid_counts >= min_valid_days


def extract_features(
    readings_df: pd.DataFrame,
    date_columns: Sequence[str] | None = None,
    window_days: int = WINDOW_DAYS,
) -> pd.DataFrame:
    """
    Extract deterministic features from the latest `window_days` daily kWh columns.

    Missingness is computed before any imputation. All-zero or all-missing rows
    never raise errors and are handled safely (with `missing_fraction` = 1.0 when all missing).
    """
    if date_columns is None:
        date_columns = list(readings_df.columns)

    if len(date_columns) == 0:
        raise ValueError("No date columns provided for feature extraction.")

    selected_cols = list(date_columns[-window_days:])
    mat = readings_df[selected_cols].to_numpy(dtype=np.float64, copy=True)
    n_rows, n_cols = mat.shape

    # Determine weekday vs weekend mask from date column names if parseable
    try:
        parsed = pd.to_datetime(selected_cols, format="mixed", errors="raise")
        is_weekend = (parsed.dayofweek >= 5).to_numpy()
    except Exception:
        is_weekend = (np.arange(n_cols) % 7) >= 5
    is_weekday = ~is_weekend

    valid_mask = ~np.isnan(mat)
    valid_counts = np.sum(valid_mask, axis=1)
    missing_fraction = 1.0 - (valid_counts / float(n_cols))

    # Safe per-row stats
    mean_kwh = np.full(n_rows, np.nan, dtype=np.float64)
    min_kwh = np.full(n_rows, np.nan, dtype=np.float64)
    max_kwh = np.full(n_rows, np.nan, dtype=np.float64)
    std_kwh = np.full(n_rows, np.nan, dtype=np.float64)
    zero_fraction = np.full(n_rows, np.nan, dtype=np.float64)
    slope_kwh = np.full(n_rows, np.nan, dtype=np.float64)
    sudden_drop_freq = np.full(n_rows, np.nan, dtype=np.float64)
    weekday_mean = np.full(n_rows, np.nan, dtype=np.float64)
    weekend_mean = np.full(n_rows, np.nan, dtype=np.float64)
    rolling_7d_mean_last = np.full(n_rows, np.nan, dtype=np.float64)
    rolling_30d_mean_last = np.full(n_rows, np.nan, dtype=np.float64)
    rolling_7d_std_mean = np.full(n_rows, np.nan, dtype=np.float64)
    recent_vs_past_ratio = np.full(n_rows, np.nan, dtype=np.float64)

    has_any = valid_counts > 0
    if np.any(has_any):
        sub = mat[has_any]
        mean_kwh[has_any] = np.nanmean(sub, axis=1)
        min_kwh[has_any] = np.nanmin(sub, axis=1)
        max_kwh[has_any] = np.nanmax(sub, axis=1)
        std_kwh[has_any] = np.nanstd(sub, axis=1)
        zero_fraction[has_any] = np.sum((sub == 0.0), axis=1) / np.maximum(valid_counts[has_any], 1)

        if np.any(is_weekday):
            wd = sub[:, is_weekday]
            wd_has = np.sum(~np.isnan(wd), axis=1) > 0
            tmp = np.full(wd.shape[0], np.nan)
            tmp[wd_has] = np.nanmean(wd[wd_has], axis=1)
            weekday_mean[has_any] = tmp

        if np.any(is_weekend):
            we = sub[:, is_weekend]
            we_has = np.sum(~np.isnan(we), axis=1) > 0
            tmp = np.full(we.shape[0], np.nan)
            tmp[we_has] = np.nanmean(we[we_has], axis=1)
            weekend_mean[has_any] = tmp

        # Rolling windows at end of series
        last7 = sub[:, -min(7, n_cols):]
        l7_has = np.sum(~np.isnan(last7), axis=1) > 0
        tmp7 = np.full(sub.shape[0], np.nan)
        tmp7[l7_has] = np.nanmean(last7[l7_has], axis=1)
        rolling_7d_mean_last[has_any] = tmp7

        last30 = sub[:, -min(30, n_cols):]
        l30_has = np.sum(~np.isnan(last30), axis=1) > 0
        tmp30 = np.full(sub.shape[0], np.nan)
        tmp30[l30_has] = np.nanmean(last30[l30_has], axis=1)
        rolling_30d_mean_last[has_any] = tmp30

        # Past 60 days vs recent 30 days
        if n_cols > 30:
            past = sub[:, :-30]
            p_has = np.sum(~np.isnan(past), axis=1) > 0
            past_mean = np.full(sub.shape[0], np.nan)
            past_mean[p_has] = np.nanmean(past[p_has], axis=1)
            recent_vs_past_ratio[has_any] = tmp30 / (past_mean + 1e-6)
        else:
            recent_vs_past_ratio[has_any] = 1.0

        # 7-day rolling std mean via pandas
        sub_df = pd.DataFrame(sub)
        r7_std = sub_df.T.rolling(window=min(7, n_cols), min_periods=2).std().T
        r7_has = np.sum(~np.isnan(r7_std.to_numpy()), axis=1) > 0
        tmp_r7 = np.full(sub.shape[0], np.nan)
        tmp_r7[r7_has] = np.nanmean(r7_std.to_numpy()[r7_has], axis=1)
        rolling_7d_std_mean[has_any] = tmp_r7

        # Sudden drop frequency: consecutive valid days where curr < 0.5 * prev and prev > 0.5
        prev = sub[:, :-1]
        curr = sub[:, 1:]
        both_valid = (~np.isnan(prev)) & (~np.isnan(curr))
        drops = both_valid & (prev > 0.5) & (curr < 0.5 * prev)
        pair_counts = np.sum(both_valid, axis=1)
        drop_rate = np.zeros(sub.shape[0], dtype=np.float64)
        valid_pairs = pair_counts > 0
        drop_rate[valid_pairs] = np.sum(drops[valid_pairs], axis=1) / pair_counts[valid_pairs]
        sudden_drop_freq[has_any] = drop_rate

        # Linear slope over valid points
        x_idx = np.arange(n_cols, dtype=np.float64)
        slopes = np.zeros(sub.shape[0], dtype=np.float64)
        for i in range(sub.shape[0]):
            row = sub[i]
            m = ~np.isnan(row)
            if np.sum(m) >= 2:
                xv = x_idx[m]
                yv = row[m]
                x_mean = xv.mean()
                denom = np.sum((xv - x_mean) ** 2)
                if denom > 0:
                    slopes[i] = np.sum((xv - x_mean) * (yv - yv.mean())) / denom
        slope_kwh[has_any] = slopes

    cv_kwh = std_kwh / (mean_kwh + 1e-6)
    weekday_weekend_ratio = weekday_mean / (weekend_mean + 1e-6)

    features = pd.DataFrame(
        {
            "mean_kwh": mean_kwh,
            "min_kwh": min_kwh,
            "max_kwh": max_kwh,
            "std_kwh": std_kwh,
            "cv_kwh": cv_kwh,
            "zero_fraction": zero_fraction,
            "missing_fraction": missing_fraction,
            "slope_kwh": slope_kwh,
            "sudden_drop_freq": sudden_drop_freq,
            "weekday_mean": weekday_mean,
            "weekend_mean": weekend_mean,
            "weekday_weekend_ratio": weekday_weekend_ratio,
            "rolling_7d_mean_last": rolling_7d_mean_last,
            "rolling_30d_mean_last": rolling_30d_mean_last,
            "rolling_7d_std_mean": rolling_7d_std_mean,
            "recent_vs_past_ratio": recent_vs_past_ratio,
        },
        index=readings_df.index,
    )
    return features[FEATURE_NAMES]
