# NaqshaAI backend — FastAPI + Shapely + matplotlib.
# Build: docker build -t naqsha-backend ./backend
# Run:   docker run --rm -p 8000:8000 -e NAQSHA_DEMO_MODE=1 naqsha-backend
#
# The backend expects to see /app/rules, /app/plan_library and
# /app/tests/briefs at runtime so the rule loader + library retrieval
# work. We copy them in from the repo root alongside the backend source.

FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
        libgeos-c1v5 \
        libgomp1 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Dependency layer first, so code changes do not bust the wheel cache.
COPY backend/pyproject.toml ./backend/pyproject.toml
RUN pip install --upgrade pip \
 && pip install \
        "pydantic>=2.6,<3" "shapely>=2.0,<3" "matplotlib>=3.8,<4" \
        "pyyaml>=6.0" "python-dotenv>=1.0" \
        "fastapi>=0.115" "uvicorn[standard]>=0.30" \
        "sqlalchemy>=2.0,<3"

# App code + data directories required at runtime.
COPY backend/app ./backend/app
COPY backend/demo_cache ./backend/demo_cache
COPY rules ./rules
COPY plan_library ./plan_library
COPY tests/briefs ./tests/briefs
COPY docs/plan.schema.json ./docs/plan.schema.json

ENV PYTHONPATH=/app/backend
ENV NAQSHA_DB_URL=sqlite:////data/naqsha.db
# Hugging Face Spaces (and most PaaS) use $PORT; default 8000 locally.
ENV PORT=8000

# Persisted SQLite goes here. On HF Spaces, mount it under /data.
VOLUME ["/data"]

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request, os, sys; \
    sys.exit(0 if urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",\"8000\")}/health', timeout=4).status==200 else 1)"

CMD ["sh", "-c", "mkdir -p /data && uvicorn app.api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
