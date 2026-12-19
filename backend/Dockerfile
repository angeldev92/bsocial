# syntax=docker/dockerfile:1
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential libpq5 curl \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
RUN pip install --upgrade pip && pip install \
    "fastapi>=0.115,<1.0" "uvicorn[standard]>=0.30,<1.0" "sqlalchemy>=2.0,<2.1" \
    "alembic>=1.13,<2.0" "psycopg[binary]>=3.1,<4.0" "pydantic>=2.7,<3.0" \
    "pydantic-settings>=2.3,<3.0" "python-multipart>=0.0.9" "email-validator>=2.1,<3.0" \
    "pyotp>=2.9,<3.0" "pillow>=10.3,<12.0" "cryptography>=42.0" "httpx>=0.27,<1.0"

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
COPY scripts ./scripts

RUN useradd --create-home --uid 10001 bsocial \
    && mkdir -p /app/var/media \
    && chown -R bsocial:bsocial /app
USER bsocial

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://localhost:8000/api/v1/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
