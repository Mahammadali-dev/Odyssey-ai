FROM python:3.11-slim

# OCR for uploaded photos and scans of reports
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Training-only packages are skipped: the server uses ml_models/xgboost_compact.npz
COPY requirements.txt .
RUN grep -viE '^(xgboost|scikit-learn|imbalanced-learn|pandas|pdf2image|sqlalchemy)' requirements.txt > runtime.txt \
    && pip install --no-cache-dir -r runtime.txt

COPY backend ./backend
COPY frontend ./frontend

CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
