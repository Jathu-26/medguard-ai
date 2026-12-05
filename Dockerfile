# Multi-stage Unified Dockerfile for MedGuard AI (Single Link Full-Stack Deployment)
# Stage 1: Build Next.js Frontend on Debian glibc (matches runner binary ABI)
FROM node:20-slim AS frontend-builder
WORKDIR /app/frontend

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --legacy-peer-deps

COPY frontend/ ./
RUN mkdir -p public
ENV NEXT_TELEMETRY_DISABLED=1
ENV NODE_ENV=production
RUN npm run build && npm prune --omit=dev

# Stage 2: Runtime Runner (Python 3.13 + Node 20 binary copied directly, no remote curl|bash)
FROM python:3.13-slim AS runner

WORKDIR /app

# Install OS runtime packages for OCR and healthchecks
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    build-essential \
    tesseract-ocr \
    libtesseract-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy Node.js runtime binary directly from official node:20-slim image
COPY --from=frontend-builder /usr/local/bin/node /usr/local/bin/node

# Install Python backend dependencies
COPY backend/requirements.txt ./backend/
RUN pip install --no-cache-dir -r ./backend/requirements.txt

# Copy Backend application and synthetic demo seed files
COPY backend/ ./backend/
COPY demo-data/ ./demo-data/

# Copy only production Next.js runtime artifacts
COPY --from=frontend-builder /app/frontend/public ./frontend/public
COPY --from=frontend-builder /app/frontend/.next ./frontend/.next
COPY --from=frontend-builder /app/frontend/node_modules ./frontend/node_modules
COPY --from=frontend-builder /app/frontend/package.json ./frontend/package.json
COPY --from=frontend-builder /app/frontend/next.config.js ./frontend/next.config.js

# Copy single-container supervisor script
COPY start.sh ./start.sh
RUN chmod +x ./start.sh

# Create writable directories and drop to non-root user
RUN mkdir -p /app/backend/uploads /app/backend/data /tmp/medguard-tmp \
    && useradd --system --uid 10001 --home-dir /app medguard \
    && chown -R medguard:medguard /app/backend/uploads /app/backend/data /app/frontend/.next /tmp/medguard-tmp

USER medguard

# Expose default port
EXPOSE 10000

ENV PORT=10000
ENV HOST=0.0.0.0
ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1
# Default to demo mode for single-container SQLite deployments.
# Set ENVIRONMENT=production explicitly when provisioning PostgreSQL, HTTPS cookies,
# STORAGE_ENCRYPTION_KEY, PROCESSING_TMP_DIR (tmpfs), and MALWARE_SCAN_COMMAND.
ENV ENVIRONMENT=demo
ENV DATABASE_URL=sqlite:///./data/medguard.db

# Health check against Next.js /health rewrite
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD curl -f http://localhost:${PORT}/health || exit 1

CMD ["./start.sh"]
