# Imagen del MVP: API FastAPI + frontend estático + SQLite en un volumen.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CARSYSTEM_DB=/app/datos/carsystem.db \
    CARSYSTEM_RESPALDOS=/app/datos/respaldos

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY data ./data

# Usuario sin privilegios; la base vive en /app/datos (volumen), nunca dentro de la imagen.
RUN useradd --create-home carsystem && mkdir -p /app/datos && chown -R carsystem /app/datos
USER carsystem

EXPOSE 8000
# init_db() se ejecuta al arrancar la app (lifespan). PORT lo define la plataforma (Render/Railway) o 8000.
CMD ["sh", "-c", "uvicorn src.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
