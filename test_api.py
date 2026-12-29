import csv
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fastapi.testclient import TestClient

from api import create_app
from warehouse import publish


class ApiTest(unittest.TestCase):
    def test_auth_filters_export_and_pinned_snapshot(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "indicadores.db"
            published = publish(path, "piloto", {"natureza": "cadastro_municipal_historico"},
                                [("3550308", "registros", "linhas", 10)])
            publish(path, "piloto", {"natureza": "cadastro_municipal_historico"},
                    [("3550308", "registros", "linhas", 12)])
            publish(path, "externo", {"natureza": "csv_fornecido"},
                    [("3550308", "estabelecimentos_sus", "estabelecimentos", None)])
            with TestClient(create_app(path, key="teste")) as client:
                self.assertEqual(client.get("/v1/recortes").status_code, 401)
                headers = {"X-API-Key": "teste"}
                route = "/v1/recortes/piloto"
                active = client.get(route, headers=headers).json()
                self.assertEqual(active["indicadores"][0]["valor"], 12)
                args = {"versao": published, "territorio": "3550308"}
                document = client.get(route, params=args, headers=headers).json()
                self.assertEqual(document["estado_operacional"], "historico")
                self.assertEqual(document["indicadores"][0]["valor"], 10)
                self.assertEqual(document["versao"], published)
                export = client.get(route + "/csv", params=args, headers=headers)
                self.assertEqual(export.headers["X-SUS-Dataset-Version"], published)
                rows = list(csv.DictReader(io.StringIO(export.text)))
                self.assertEqual(float(rows[0]["valor"]), document["indicadores"][0]["valor"])
                response = client.get("/v1/recortes/externo", headers=headers).json()
                self.assertIsNone(response["indicadores"][0]["valor"])
                self.assertEqual(response["estado_operacional"], "fonte_nao_validada")
                self.assertEqual(client.get(route, params={"limite": 0}, headers=headers).status_code, 422)
