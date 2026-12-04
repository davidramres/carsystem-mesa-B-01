@echo off
echo ===================================================
echo   Iniciando MVP Carsystem 360 - Nivel Alto
echo ===================================================

if not exist .venv (
    echo [1/4] Creando entorno virtual de Python...
    python -m venv .venv
)

call .venv\Scripts\activate.bat

echo [2/4] Instalando dependencias...
python -m pip install -q -r requirements.txt

if not exist .env (
    echo [AVISO] No se encontro archivo .env. Copiando desde .env.example...
    copy .env.example .env
    echo [AVISO] Edita .env: define ADMIN_PASS y ASESOR_PASS ^(min. 10 caracteres^) y SECRET_KEY. Con los valores de ejemplo no se crean usuarios.
)

echo [3/4] Inicializando base de datos SQLite y cargando CSV...
python -c "from src.database import init_db; init_db()"
if errorlevel 1 (
    echo [ERROR] Fallo init_db. Revisa src\database.py
    exit /b 1
)

echo [4/4] Levantando servidor FastAPI en http://localhost:8000 ...
python -m uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload --no-server-header
