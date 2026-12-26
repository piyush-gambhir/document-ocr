# syntax=docker/dockerfile:1
FROM python:3.14-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 && rm -rf /var/lib/apt/lists/*
COPY requirements.lock ./
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install -r requirements.lock
# Copy only the minimal modules needed to warm ONNX models so edits to other
# core/*.py extractors reuse the cached model layer.
COPY core/__init__.py core/ocr_engine.py core/kyc_ocr.py core/model_setup.py core/
ARG DOCUMENT_OCR_KYC_LANGS=en
ENV DOCUMENT_OCR_KYC_LANGS=${DOCUMENT_OCR_KYC_LANGS}
RUN python -m core.model_setup
COPY core/ core/
COPY deploy/docker/server.py server.py
RUN useradd --create-home --uid 10001 ocr && mkdir -p /var/lib/document-ocr/jobs && chown -R ocr:ocr /app /var/lib/document-ocr
USER ocr
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=120s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-keep-alive", "30"]
