"""
CSV validation and safe export helpers for SmartGrid AI.
"""

from __future__ import annotations

import csv
import io
import os
from typing import Any

import numpy as np
import pandas as pd

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "25"))
MAX_UPLOAD_ROWS = int(os.getenv("MAX_UPLOAD_ROWS", "50000"))

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value: Any) -> str:
    """Escape leading spreadsheet formula characters to prevent CSV formula injection."""
    if value is None:
        return ""
    text = str(value)
    if text.startswith(_FORMULA_PREFIXES):
        return "'" + text
    return text


def build_safe_csv(headers: list[str], rows: list[list[Any]]) -> str:
    """Serialize rows to CSV with formula injection sanitization."""
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow([sanitize_csv_cell(h) for h in headers])
    for row in rows:
        writer.writerow([sanitize_csv_cell(cell) for cell in row])
    return buf.getvalue()


def validate_and_parse_csv(raw_bytes: bytes, filename: str) -> tuple[pd.DataFrame, list[str], list[str]]:
    """
    Validate uploaded CSV bytes and return (normalized_df, sorted_date_columns, warnings).
    Raises ValueError with an actionable message on schema or data errors.
    """
    if not filename.lower().endswith(".csv"):
        raise ValueError("Only .csv files are accepted.")

    max_bytes = MAX_UPLOAD_MB * 1024 * 1024
    if len(raw_bytes) == 0:
        raise ValueError("Uploaded CSV file is empty.")
    if len(raw_bytes) > max_bytes:
        raise ValueError(f"Uploaded file exceeds the {MAX_UPLOAD_MB} MB limit.")

    try:
        df = pd.read_csv(io.BytesIO(raw_bytes), low_memory=False)
    except Exception as exc:
        raise ValueError(f"Could not parse CSV file: {exc}") from exc

    df.columns = [str(c).strip() for c in df.columns]

    if "CONS_NO" not in df.columns:
        raise ValueError("Missing required column 'CONS_NO'.")

    if len(df) == 0:
        raise ValueError("CSV contains a header but no consumer rows.")
    if len(df) > MAX_UPLOAD_ROWS:
        raise ValueError(f"CSV row count ({len(df)}) exceeds limit ({MAX_UPLOAD_ROWS}).")

    # Validate CONS_NO
    if df["CONS_NO"].isna().any():
        raise ValueError("Found empty CONS_NO values; every row must have a non-empty consumer ID.")
    df["CONS_NO"] = df["CONS_NO"].astype(str).str.strip()
    if (df["CONS_NO"] == "").any():
        raise ValueError("Found blank CONS_NO values; every row must have a non-empty consumer ID.")
    if df["CONS_NO"].duplicated().any():
        dup_count = int(df["CONS_NO"].duplicated().sum())
        raise ValueError(f"Found {dup_count} duplicate CONS_NO entries. Consumer IDs must be unique within an upload.")

    # Ignore FLAG column if present (never use as input feature)
    warnings: list[str] = []
    if "FLAG" in df.columns:
        warnings.append("Input contained a FLAG column; it will be ignored during inference.")

    date_cols_raw = [c for c in df.columns if c not in ("CONS_NO", "FLAG")]
    if len(date_cols_raw) == 0:
        raise ValueError("No daily consumption date columns found.")

    try:
        parsed_dates = pd.to_datetime(date_cols_raw, format="mixed", errors="raise")
    except Exception as exc:
        raise ValueError(f"Invalid date column header detected: {exc}") from exc

    date_pairs = sorted(zip(parsed_dates, date_cols_raw), key=lambda x: x[0])
    sorted_orig_cols = [orig for _, orig in date_pairs]
    canonical_dates = [dt.strftime("%Y-%m-%d") for dt, _ in date_pairs]

    if len(set(canonical_dates)) != len(canonical_dates):
        raise ValueError("Duplicate date columns detected after date normalization.")

    readings = df[sorted_orig_cols].copy()
    readings.columns = canonical_dates

    # Validate numeric values (blank is missing, 0 is valid, negative/non-numeric rejected)
    non_numeric_cells = 0
    negative_cells = 0
    for col in canonical_dates:
        orig_series = readings[col]
        non_null_mask = orig_series.notna() & (orig_series.astype(str).str.strip() != "")
        numeric_series = pd.to_numeric(orig_series, errors="coerce")
        bad_non_num = non_null_mask & numeric_series.isna()
        if bad_non_num.any():
            non_numeric_cells += int(bad_non_num.sum())
        neg_mask = numeric_series < 0
        if neg_mask.any():
            negative_cells += int(neg_mask.sum())
        readings[col] = numeric_series.astype(np.float64)

    if non_numeric_cells > 0:
        raise ValueError(
            f"Detected {non_numeric_cells} non-numeric consumption entries. Only numeric kWh values or blanks are allowed."
        )
    if negative_cells > 0:
        raise ValueError(
            f"Detected {negative_cells} negative consumption entries. Daily kWh readings must be >= 0."
        )

    if len(canonical_dates) < 90:
        warnings.append(
            f"Upload has {len(canonical_dates)} date columns (recommended: 90-day window). "
            "Consumers with fewer than 45 valid readings will be marked Unscorable."
        )

    normalized_df = pd.concat([df[["CONS_NO"]], readings], axis=1)
    return normalized_df, canonical_dates, warnings
