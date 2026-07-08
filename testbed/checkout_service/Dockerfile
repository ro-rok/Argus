# Build context is testbed/ (repo root of the testbed), so this Dockerfile
# can COPY the shared common/ package alongside its own service directory.
FROM python:3.12.4-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app

COPY checkout_service/requirements.txt /app/checkout_service/requirements.txt
RUN pip install --no-cache-dir -r /app/checkout_service/requirements.txt

COPY common /app/common
COPY checkout_service /app/checkout_service

EXPOSE 8080

HEALTHCHECK --interval=5s --timeout=3s --start-period=5s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8080/healthz', timeout=2)" || exit 1

CMD ["uvicorn", "checkout_service.main:app", "--host", "0.0.0.0", "--port", "8080"]
