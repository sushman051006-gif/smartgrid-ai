"""
FastAPI application entry point for SmartGrid AI.
"""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.database import init_db
from backend.routes.api import router as api_router
from backend.services.ml_service import ml_service

load_dotenv(Path(__file__).resolve().parent / ".env")
load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    ml_service.load_artifacts()
    yield


app = FastAPI(
    title="SmartGrid AI API",
    description="Explainable Machine Learning API for Electricity Theft Detection",
    version="1.0.0",
    lifespan=lifespan,
)

frontend_origin = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
allowed_origins = list(
    {
        frontend_origin,
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    }
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(api_router)
