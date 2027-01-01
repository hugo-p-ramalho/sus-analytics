"""API somente leitura para indicadores agregados de saúde."""
import csv
from hmac import compare_digest
import io
import os
from pathlib import Path
import sqlite3
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Response, Security
from fastapi.security import APIKeyHeader
from fastapi.staticfiles import StaticFiles

from warehouse import list_scopes, query, query_page

ROOT = Path(__file__).resolve().parent
KEY = APIKeyHeader(name="X-API-Key", auto_error=False)


def operational_status(metadata):
    if metadata["natureza"] == "cadastro_municipal_historico":
        return "historico"
    if metadata["natureza"] == "metas_municipais_publicadas":
        return "relatorio_oficial_publicado"
    if metadata["natureza"] == "vigilancia_dengue":
        return "serie_publica_completa" if metadata["cobertura_completa"] else "serie_publica_parcial"
    return "fonte_nao_validada"


def create_app(path=None, key=None):
    path = Path(path or os.environ["SUS_DB"])
    secret = (os.getenv("SUS_API_KEY", "") if key is None else key).encode()
    if os.getenv("SUS_REQUIRE_KEY") == "1" and not secret:
        raise ValueError("SUS_API_KEY é obrigatória")
    # Validate database schema before accepting requests.
    if not list_scopes(path):
        raise ValueError("Banco sem recortes ativos")
    app = FastAPI(title="SUS Analytics", version="1.0.0")

    def authorize(key: str | None = Security(KEY)):
        if secret and not compare_digest((key or "").encode(), secret):
            raise HTTPException(401, "Chave ausente ou inválida")

    def load(scope, version=None, **page):
        try:
            if page:
                return query_page(path, scope, version, **page)
            return query(path, scope, version)
        except ValueError as exc:
            raise HTTPException(404, "Recorte ou versão inexistente") from exc
        except sqlite3.Error as exc:
            raise HTTPException(503, "Banco indisponível") from exc

    def available_scopes():
        try:
            return list_scopes(path)
        except sqlite3.Error as exc:
            raise HTTPException(503, "Banco indisponível") from exc

    @app.get("/health")
    def health():
        if not available_scopes():
            raise HTTPException(503, "Banco sem recortes ativos")
        return {"status": "ok"}

    @app.get("/v1/recortes", dependencies=[Depends(authorize)])
    def scopes():
        return {"recortes": available_scopes()}

    @app.get("/v1/recortes/{recorte}", dependencies=[Depends(authorize)])
    def indicators(recorte: str, response: Response, versao: str | None = None,
                   territorio: str | None = None,
                   limite: Annotated[int, Query(ge=1, le=1000)] = 100,
                   offset: Annotated[int, Query(ge=0)] = 0):
        version, metadata, total, rows = load(recorte, versao, territory=territorio,
                                               limit=limite, offset=offset)
        state = operational_status(metadata)
        response.headers["Cache-Control"] = "no-store"
        return dict(versao=version, metadados=metadata, estado_operacional=state,
                    total=total, indicadores=[
                        dict(territorio=r[0], indicador=r[1], unidade=r[2], valor=r[3])
                        for r in rows])

    @app.get("/v1/recortes/{recorte}/csv", dependencies=[Depends(authorize)])
    def download(recorte: str, versao: str | None = None):
        version, metadata, rows = load(recorte, versao)
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer)
        writer.writerow(("versao", "territorio", "indicador", "unidade", "valor"))
        writer.writerows((version, *row) for row in rows)
        return Response(buffer.getvalue(), media_type="text/csv", headers={
            "Cache-Control": "no-store", "X-SUS-Dataset-Version": version,
            "X-SUS-Operational-Status": operational_status(metadata)})

    app.mount("/painel", StaticFiles(directory=ROOT/"web", html=True), name="painel")
    return app
