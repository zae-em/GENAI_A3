ARG ANCHOR_BASE_IMAGE=python:3.12-slim
FROM ${ANCHOR_BASE_IMAGE}
WORKDIR /app
COPY pyproject.toml requirements.lock ./
COPY app ./app
COPY eval ./eval
RUN pip install --no-cache-dir -r requirements.lock && pip install --no-cache-dir --no-deps .
COPY . .
ENV PYTHONUNBUFFERED=1
CMD ["python", "-m", "uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
