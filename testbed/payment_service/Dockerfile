# Build context is testbed/ (repo root of the testbed), so this Dockerfile
# can COPY the shared common/ package alongside its own service directory.
FROM python:3.12.4-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app

# M8.4: iproute2 provides `tc`, used exclusively by the external chaos
# controller (backend/chaos/controller/faults.py::LatencyInjectionDriver)
# to add/remove a netem delay qdisc on this container's own network
# interface for chaos-002. Not used by payment_service's own application
# code -- this service remains pure/deterministic (see main.py docstring).
# Requires cap_add: [NET_ADMIN] on this service in docker-compose.yml.
RUN apt-get update \
    && apt-get install -y --no-install-recommends iproute2 \
    && rm -rf /var/lib/apt/lists/*

COPY payment_service/requirements.txt /app/payment_service/requirements.txt
RUN pip install --no-cache-dir -r /app/payment_service/requirements.txt

COPY common /app/common
COPY payment_service /app/payment_service

EXPOSE 8080

HEALTHCHECK --interval=5s --timeout=3s --start-period=5s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/healthz', timeout=2)" || exit 1

CMD ["uvicorn", "payment_service.main:app", "--host", "0.0.0.0", "--port", "8080"]
