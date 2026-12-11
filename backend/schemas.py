"""Pydantic request and response schemas for SmartGrid AI."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    status: str
    model_loaded: bool
    model_version: str | None = None
    threshold: float | None = None
    observation_window_days: int | None = None
    database_status: str


class UploadResponse(BaseModel):
    upload_id: int
    filename: str
    status: str
    row_count: int
    date_columns_count: int
    warnings: list[str]
    preview: list[dict[str, Any]]


class PredictRequest(BaseModel):
    upload_id: int


class PredictResponse(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    upload_id: int
    status: str
    model_version: str
    threshold: float
    total_consumers: int
    suspicious_count: int
    not_flagged_count: int
    unscorable_count: int
    prediction_ids: list[int]


class AlertStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(Pending Review|Confirmed Review|Dismissed)$")
