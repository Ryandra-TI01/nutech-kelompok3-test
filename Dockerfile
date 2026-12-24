# ==========================================
# Stage 1: Builder (mengandung build tools)
# ==========================================
FROM python:3.12-alpine AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /build

RUN apk add --no-cache build-base libpq-dev

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# ==========================================
# Stage 2: Production (minimal, tanpa build tools)
# ==========================================
FROM python:3.12-alpine AS production

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

# Hanya library runtime yang dibutuhkan (libpq untuk psycopg, curl untuk healthcheck)
RUN apk add --no-cache libpq curl && \
    addgroup -S appgroup && adduser -S appuser -G appgroup

WORKDIR /srv/app

# Salin HANYA venv & kode runtime (tanpa tests/, git, credential, build tools)
COPY --from=builder /opt/venv /opt/venv
COPY app ./app

RUN chown -R appuser:appgroup /srv/app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -fsS http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]