# The api container (design §07): the migrations run first, then uvicorn on port 8000.
FROM python:3.13-slim

# The core comes from PyPI, not from the monorepo: the image runs a published release.
ARG CORE_VERSION=0.4.0

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY pyproject.toml README.md alembic.ini ./
COPY splitpy_app ./splitpy_app
RUN pip install "splitpy-core==${CORE_VERSION}" .

RUN useradd --system --no-create-home splitpy
USER splitpy

EXPOSE 8000
# DATABASE_URL and JWT_SECRET are required, see .env.example. LOG_LEVEL is lowercase, as uvicorn wants it.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn --factory splitpy_app.main:app --host 0.0.0.0 --port 8000 --log-level \"${LOG_LEVEL:-info}\""]
