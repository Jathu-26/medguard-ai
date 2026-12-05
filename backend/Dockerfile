# Backend Dockerfile for MedGuard AI
FROM python:3.13-slim

WORKDIR /app

# Install system dependencies for OCR and image parsing
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    tesseract-ocr \
    libtesseract-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Python requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source code
COPY . .

# Create writable directories and drop to non-root user
RUN mkdir -p uploads data \
    && useradd --system --uid 10001 medguard \
    && chown -R medguard:medguard /app/uploads /app/data
USER medguard

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD curl -f http://localhost:8000/ready || exit 1

# Start FastAPI application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
