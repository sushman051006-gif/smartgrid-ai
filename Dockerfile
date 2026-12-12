FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# OpenMP runtime needed by scikit-learn / numba on Debian slim
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.lock.txt ./
RUN pip install --upgrade pip && pip install --no-cache-dir -r requirements.lock.txt

COPY backend/ ./backend/
COPY ml/ ./ml/
COPY models/ ./models/
COPY data/sample/ ./data/sample/
COPY data/manifest.json ./data/manifest.json

RUN mkdir -p /app/data

EXPOSE 8000

CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
