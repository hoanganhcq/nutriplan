FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 \
    YOLO_OFFLINE=true YOLO_AUTOINSTALL=false OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
WORKDIR /app
COPY ai/requirements.txt ./ai/requirements.txt
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --index-url https://download.pytorch.org/whl/cpu torch==2.11.0 torchvision==0.26.0 \
    && pip install -r ai/requirements.txt fastapi==0.135.2 uvicorn==0.44.0 'boto3>=1.39,<2' \
    && pip check \
    && useradd --create-home --uid 10001 vision
COPY ai/models/vietfood ./ai/models/vietfood
COPY ai/src/vision ./ai/src/vision
COPY data/knowledge_base/vietfood/data/model_mapping.json ./data/knowledge_base/vietfood/data/
COPY tests/fixtures/vietfood_demo.jpg ./tests/fixtures/
USER vision
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn ai.src.vision.http_service:app --host ${UVICORN_HOST:-0.0.0.0} --port ${PORT:-8000} --no-access-log"]
