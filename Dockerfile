FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY pyproject.toml README.md ./
COPY apps/api/src ./apps/api/src
COPY alembic.ini ./alembic.ini
COPY migrations ./migrations
RUN pip install --no-cache-dir .

RUN useradd --create-home --uid 10001 verideploy
USER verideploy
EXPOSE 8000 8001 8002

CMD ["uvicorn", "verideploy.main:app", "--app-dir", "apps/api/src", "--host", "0.0.0.0", "--port", "8000"]
