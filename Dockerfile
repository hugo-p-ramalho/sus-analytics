FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 SUS_REQUIRE_KEY=1 SUS_DB=/dados/indicadores.db
COPY requirements-api.txt .
RUN python -m pip install --no-cache-dir -r requirements-api.txt
COPY api.py warehouse.py dados.py auditar_municipal.py ./
COPY web/ web/
USER 65532:65532
EXPOSE 8000
HEALTHCHECK CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).close()"]
CMD ["python", "-m", "uvicorn", "api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
