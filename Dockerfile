# ============================================================================
# Academic Paper Finder & Downloader - Dockerfile (multi-stage)
# Author / Creator: Hamid Yarali (حمید یارعلی)
#
# Docker is OPTIONAL. The primary, recommended way to run this application
# locally is via the scripts/ install/run scripts for your platform. This
# Dockerfile is provided for users who prefer a containerized deployment.
# ============================================================================

# ---------- Stage 1: build the frontend ----------
FROM node:18-alpine AS frontend-build
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

# ---------- Stage 2: backend runtime ----------
FROM python:3.11-slim AS runtime

LABEL maintainer="Hamid Yarali (حمید یارعلی)" \
      org.opencontainers.image.title="Academic Paper Finder & Downloader" \
      org.opencontainers.image.authors="Hamid Yarali" \
      org.opencontainers.image.licenses="MIT"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_HOST=0.0.0.0 \
    APP_PORT=8765

WORKDIR /app

# System dependencies that some parsers (PyMuPDF, OCR) may need at runtime.
RUN apt-get update && apt-get install -y --no-install-recommends \
        libglib2.0-0 \
        libsm6 \
        libxext6 \
        libxrender1 \
        tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/ ./backend/
COPY --from=frontend-build /app/frontend/dist ./frontend/dist

RUN mkdir -p data/database data/projects data/downloads data/reports data/logs data/cache

EXPOSE 8765

WORKDIR /app/backend
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8765"]
