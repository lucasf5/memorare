# syntax=docker/dockerfile:1.7

FROM node:22-alpine AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.13-slim AS api
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
WORKDIR /src
COPY api/pyproject.toml ./
COPY api/memorare ./memorare
RUN pip install .

FROM python:3.13-slim
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MEMORARE_STATIC_DIR=/app/static \
    MEMORARE_DATABASE_URL=sqlite+aiosqlite:////data/memorare.db
RUN useradd --create-home --uid 10001 memorare && mkdir /data && chown memorare /data
WORKDIR /app
COPY --from=api /opt/venv /opt/venv
COPY api/alembic.ini ./
COPY api/migrations ./migrations
COPY --from=web /web/dist ./static
USER memorare
VOLUME ["/data"]
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:' + __import__('os').environ.get('PORT', '8000') + '/api/health', timeout=3)"
CMD ["sh", "-c", "alembic upgrade head && if [ \"$MEMORARE_SEED_DEMO\" = true ]; then python -m memorare.seed; fi && exec uvicorn --factory memorare.main:create_app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
