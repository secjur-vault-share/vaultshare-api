FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

ENV UV_COMPILE_BYTECODE=1
ENV UV_LINK_MODE=copy
ENV PYTHONUNBUFFERED=1

COPY pyproject.toml ./

RUN uv pip install --system django djangorestframework djangorestframework-simplejwt psycopg[binary] celery redis structlog django-environ django-cors-headers pytest-django pytest ruff mypy django-stubs httpx

COPY . .

EXPOSE 8000
