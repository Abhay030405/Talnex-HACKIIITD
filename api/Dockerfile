FROM python:3.10-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# libatomic1: Playwright's bundled Node driver needs it, and Debian 13 slim images no longer include it.
# Playwright only attaches to a remote browser (TinyFish or Browserless), so no browser is installed here.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml ./
COPY talnex_ai ./talnex_ai
COPY migrations ./migrations
RUN pip install . && useradd --create-home --uid 10001 talnex

USER talnex
EXPOSE 8080
# The API applies the migrations itself when it starts.
CMD ["uvicorn", "talnex_ai.app.main:app", "--host", "0.0.0.0", "--port", "8080", "--app-dir", "/app"]
