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

    def test_page_is_filtered_and_pinned_to_its_version(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "indicadores.db"
            meta = {"natureza": "cadastro_municipal_historico"}
            facts = [("3550308", "a", "linhas", 1), ("3550308", "b", "linhas", 2),
                     ("3509502", "a", "linhas", 3)]
            version = publish(path, "piloto", meta, facts)
            with TestClient(create_app(path, key="teste")) as client:
                headers = {"X-API-Key": "teste"}
                route = "/v1/recortes/piloto"
                params = {"territorio": "3550308", "limite": 1}
                first = client.get(route, params=params, headers=headers).json()
                self.assertEqual(first["total"], 2)
                self.assertEqual(first["indicadores"][0]["indicador"], "a")
                publish(path, "piloto", meta, [("3550308", "c", "linhas", 4)])
                second = client.get(route, params=params | {"versao": version, "offset": 1},
                                    headers=headers).json()
                self.assertEqual(second["versao"], version)
                self.assertEqual(second["total"], 2)
                self.assertEqual([row["valor"] for row in second["indicadores"]], [2])
                outside = client.get(route, params=params | {"versao": version, "offset": 2},
                                     headers=headers).json()
                self.assertEqual(outside["total"], 2)
                self.assertEqual(outside["indicadores"], [])
                huge_offset = client.get(route, params=params | {"versao": version, "offset": 2**63},
                                         headers=headers).json()
                self.assertEqual(huge_offset, outside)
