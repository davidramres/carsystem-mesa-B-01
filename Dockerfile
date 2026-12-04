# Imagen del MVP Carsystem 360: API FastAPI + frontend estático + asistente con IA + SQLite en un volumen.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    CARSYSTEM_DB=/app/datos/carsystem.db \
    CARSYSTEM_RESPALDOS=/app/datos/respaldos

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY src ./src
COPY data ./data

# Usuario sin privilegios; la base vive en /app/datos (volumen), nunca dentro de la imagen.
RUN useradd --create-home --uid 10001 carsystem && mkdir -p /app/datos && chown -R carsystem /app/datos
USER carsystem

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/salud', timeout=3)"

# init_db() y el programador de recordatorios arrancan con la app (lifespan).
# PORT lo define la plataforma (Render/Railway) o se usa 8000. Un solo proceso: el programador no se duplica.
CMD ["sh", "-c", "uvicorn src.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --no-server-header --forwarded-allow-ips='*'"]
