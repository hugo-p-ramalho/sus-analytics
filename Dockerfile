FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 SUS_REQUIRE_KEY=1 SUS_DB=/dados/indicadores.db
RUN --mount=type=bind,source=.,target=/src --mount=type=secret,id=cloud_ca \
    if [ -f /run/secrets/cloud_ca ]; then export PIP_CERT=/run/secrets/cloud_ca; fi && \
    python -m pip install --no-cache-dir -r /src/requirements-api.txt && \
    cp /src/api.py /src/warehouse.py /src/dados.py /src/auditar_municipal.py /src/rag_municipal.py /src/dengue_sp.py . && \
    cp -r /src/web . && chmod -R a+rX /app
USER 65532:65532
EXPOSE 8000
HEALTHCHECK CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).close()"]
CMD ["python", "-m", "uvicorn", "api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
