# HorizonSeed demo engine — production-shaped plumbing, demo analysis.
# Stdlib-only Python: no pip install, no network egress at runtime by default
# (model client disabled; HS_MODEL_ENABLED=0).
# poppler-utils provides pdftotext for submitted-PDF text extraction.
#
# Base image is pinned to the Docker Official Image multi-platform index
# digest published for python:3.12-slim on 2027-01-01. Refresh deliberately
# and rebuild on a schedule; apt packages remain repository-current.
FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76

RUN apt-get update \
 && apt-get install -y --no-install-recommends poppler-utils \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --system --uid 10001 --home /app horizonseed

WORKDIR /app
COPY horizonseed_engine ./horizonseed_engine
COPY ENGINE_README.md ./ENGINE_README.md

LABEL org.opencontainers.image.title="HorizonSeed demo engine" \
      org.opencontainers.image.version="0.1.0" \
      org.opencontainers.image.description="Demo only: offline extractor, heuristic pairing, unvalidated"

ENV PYTHONPATH=/app \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HS_HOST=0.0.0.0 \
    HS_PORT=8000 \
    HS_MODEL_ENABLED=0 \
    HS_MODEL_EXTRACTION_ENABLED=0

# Numeric UID:GID so orchestrators can verify non-root without /etc/passwd.
USER 10001:10001
EXPOSE 8000

# Liveness only; /health is unauthenticated and returns no document data.
# Uses HS_PORT so a port override does not silently break the check.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python3 -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('HS_PORT','8000')+'/health', timeout=4)"

# SIGTERM is handled in server.main for graceful shutdown.
STOPSIGNAL SIGTERM
CMD ["python3", "-m", "horizonseed_engine.server"]
