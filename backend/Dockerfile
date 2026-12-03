FROM python:3.12-slim

# Build context must be the repository root, not backend/:
# docker build -f backend/Dockerfile -t nutriplan-api:ci .

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app/backend
COPY backend/pyproject.toml ./
COPY backend/constraints-linux-py312.txt ./
COPY backend/app ./app
RUN pip install -c constraints-linux-py312.txt . && useradd --create-home --uid 10001 nutriplan
# Preserve repository layout for backend/services/vietfood.py.
# ML checkpoints and torch are absent from the manual-entry API image.
COPY ai/src /app/ai/src
COPY data/knowledge_base/vietfood /app/data/knowledge_base/vietfood

USER nutriplan
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
