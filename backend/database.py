"""
SQLite database configuration and SQLAlchemy ORM models for SmartGrid AI.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    create_engine,
    event,
)
from sqlalchemy.orm import DeclarativeBase, relationship, sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "smartgrid.db"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH.as_posix()}")

if DATABASE_URL.startswith("sqlite:///"):
    db_file = Path(DATABASE_URL.replace("sqlite:///", "", 1))
    if not db_file.is_absolute():
        db_file = PROJECT_ROOT / db_file
        DATABASE_URL = f"sqlite:///{db_file.as_posix()}"
    db_file.parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
    future=True,
)


@event.listens_for(engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record) -> None:
    if DATABASE_URL.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


class Base(DeclarativeBase):
    pass


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Upload(Base):
    __tablename__ = "uploads"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    status = Column(String(32), default="uploaded", nullable=False)
    row_count = Column(Integer, default=0, nullable=False)
    scorable_count = Column(Integer, default=0, nullable=False)
    unscorable_count = Column(Integer, default=0, nullable=False)
    warning_count = Column(Integer, default=0, nullable=False)

    consumptions = relationship("Consumption", back_populates="upload", cascade="all, delete-orphan")
    predictions = relationship("Prediction", back_populates="upload", cascade="all, delete-orphan")


class Consumer(Base):
    __tablename__ = "consumers"

    id = Column(Integer, primary_key=True, index=True)
    external_id = Column(String(128), unique=True, nullable=False, index=True)

    consumptions = relationship("Consumption", back_populates="consumer", cascade="all, delete-orphan")
    predictions = relationship("Prediction", back_populates="consumer", cascade="all, delete-orphan")


class Consumption(Base):
    __tablename__ = "consumption"

    id = Column(Integer, primary_key=True)
    upload_id = Column(Integer, ForeignKey("uploads.id", ondelete="CASCADE"), nullable=False)
    consumer_id = Column(Integer, ForeignKey("consumers.id", ondelete="CASCADE"), nullable=False)
    date = Column(String(10), nullable=False)
    kwh = Column(Float, nullable=True)

    upload = relationship("Upload", back_populates="consumptions")
    consumer = relationship("Consumer", back_populates="consumptions")

    __table_args__ = (
        UniqueConstraint("upload_id", "consumer_id", "date", name="uq_upload_consumer_date"),
        Index("ix_consumption_upload_consumer", "upload_id", "consumer_id"),
    )


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, index=True)
    upload_id = Column(Integer, ForeignKey("uploads.id", ondelete="CASCADE"), nullable=False)
    consumer_id = Column(Integer, ForeignKey("consumers.id", ondelete="CASCADE"), nullable=False)
    score = Column(Integer, nullable=True)  # 0..100 or None if Unscorable
    label = Column(String(32), nullable=False, index=True)  # Suspicious | Not flagged | Unscorable
    model_version = Column(String(64), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    upload = relationship("Upload", back_populates="predictions")
    consumer = relationship("Consumer", back_populates="predictions")
    explanations = relationship("Explanation", back_populates="prediction", cascade="all, delete-orphan")
    alert = relationship("Alert", back_populates="prediction", uselist=False, cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_predictions_upload_score", "upload_id", "score"),
    )


class Explanation(Base):
    __tablename__ = "explanations"

    id = Column(Integer, primary_key=True)
    prediction_id = Column(Integer, ForeignKey("predictions.id", ondelete="CASCADE"), nullable=False, index=True)
    feature = Column(String(64), nullable=False)
    feature_value = Column(Float, nullable=True)
    contribution = Column(Float, nullable=False)

    prediction = relationship("Prediction", back_populates="explanations")


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True)
    prediction_id = Column(Integer, ForeignKey("predictions.id", ondelete="CASCADE"), unique=True, nullable=False)
    status = Column(String(32), default="Pending Review", nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    prediction = relationship("Prediction", back_populates="alert")


def init_db() -> None:
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
