FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34 AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 UV_LINK_MODE=copy
WORKDIR /app
RUN pip install --no-cache-dir uv==0.9.17 && groupadd -g 10001 app && useradd -u 10001 -g app -m app && mkdir /state && chown app:app /state
COPY pyproject.toml uv.lock ./
COPY src ./src
RUN uv sync --frozen --no-dev
ENV PATH="/app/.venv/bin:$PATH" MAROC_ROOT=/app
COPY params.yaml ./

FROM base AS trainer
RUN uv sync --frozen --no-dev --extra train --extra ops
COPY dvc.yaml .dvcignore ./
COPY .dvc/config ./.dvc/config
ENV MLFLOW_DISABLE_AGENT_HINT=1 PREFECT_SERVER_ANALYTICS_ENABLED=false
USER app
CMD ["python", "-m", "maroc_connect.flow"]

FROM base AS web
RUN uv sync --frozen --no-dev --extra web
COPY web ./web
USER app
EXPOSE 8001
WORKDIR /app/web
CMD ["gunicorn", "dashboard.wsgi:application", "--bind", "0.0.0.0:8001", "--workers", "2", "--access-logfile", "-"]

FROM base AS api
COPY models ./models
USER app
EXPOSE 8000
HEALTHCHECK --interval=20s --timeout=3s --start-period=20s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
CMD ["uvicorn", "maroc_connect.api:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
