# syntax=docker/dockerfile:1
# Globalcorp Insurance API. Tests run in the pipeline's Test step, not here.

FROM python:3.13-slim AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /src
COPY requirements.txt .
RUN python -m venv /venv && /venv/bin/pip install -r requirements.txt
COPY pyproject.toml .
COPY src/ src/
RUN /venv/bin/pip install --no-deps .

FROM python:3.13-slim
LABEL org.opencontainers.image.title="globalcorp-insurance" \
      org.opencontainers.image.description="Globalcorp Insurance API (policies and claims)"
# Numeric UID so Kubernetes runAsNonRoot can verify it.
RUN groupadd -g 10001 app && useradd -u 10001 -g app -M -s /usr/sbin/nologin app
COPY --from=build /venv /venv
ENV PATH="/venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 STORAGE_MODE=memory
USER 10001:10001
EXPOSE 8080
CMD ["uvicorn", "--factory", "insurance.api:app", "--host", "0.0.0.0", "--port", "8080", "--no-access-log"]
