# Build context is testbed/ (repo root of the testbed). load-generator has
# no dependency on common/ (it isn't an instrumented service, just an HTTP
# client), so only its own directory is copied.
FROM python:3.12.4-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

COPY load_generator/requirements.txt /app/load_generator/requirements.txt
RUN pip install --no-cache-dir -r /app/load_generator/requirements.txt

COPY load_generator /app/load_generator

CMD ["python", "load_generator/generate.py"]
