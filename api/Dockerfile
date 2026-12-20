FROM python:3.10-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# libatomic1: Playwright's bundled Node driver needs it, and Debian 13 slim images no longer include it.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml ./
COPY talnex_ai ./talnex_ai
RUN pip install . && useradd --create-home --uid 10001 talnex

USER talnex
CMD ["python", "-m", "talnex_ai.worker"]
