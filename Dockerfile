FROM ghcr.io/astral-sh/uv:python3.11-bookworm-slim

RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY src ./src
COPY migrations ./migrations
COPY config ./config
COPY tests ./tests
RUN uv sync --frozen --extra dev
ENV PATH="/app/.venv/bin:$PATH"
CMD ["uvicorn", "uap_oracle.api:app", "--host", "0.0.0.0", "--port", "8000"]
