# Build context is testbed/ (repo root of the testbed), so this Dockerfile
# can COPY the shared common/ package alongside its own service directory.
FROM python:3.12.4-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app

# M8.4: stress-ng provides bounded, safety-capped synthetic CPU load for
# chaos-003 (backend/chaos/controller/faults.py::ResourcePressureDriver);
# procps provides pgrep/pkill, used by the same driver to detect/stop it.
# Both are invoked exclusively by the external chaos controller via
# `docker exec` -- not used by catalog_service's own application code.
RUN apt-get update \
    && apt-get install -y --no-install-recommends stress-ng procps \
    && rm -rf /var/lib/apt/lists/*

COPY catalog_service/requirements.txt /app/catalog_service/requirements.txt
RUN pip install --no-cache-dir -r /app/catalog_service/requirements.txt

COPY common /app/common
COPY catalog_service /app/catalog_service

EXPOSE 8080

HEALTHCHECK --interval=5s --timeout=3s --start-period=5s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/healthz', timeout=2)" || exit 1

CMD ["uvicorn", "catalog_service.main:app", "--host", "0.0.0.0", "--port", "8080"]
