import json
import unittest

from auditar_municipal import audit


class MunicipalAuditTest(unittest.TestCase):
    def test_counts_rows_separately_from_cnes(self):
        payload = [{"id": "9324", "unidade": "Pessoas", "resultados": [{"series": [
            {"localidade": {"id": "3550308", "nome": "São Paulo", "nivel": {"id": "N6"}},
             "serie": {"2014": "10000"}}
        ]}]}]
        header = "ID,CNES,REGIAO5,CODDIST,SA_DEPADM,DEPADM\n"
        counts = audit((header+"1,123.000000,Centro,01,1,Municipal\n"
                                "2,0000123,Leste,02,1,Municipal\n"
                                "3,,Leste,02,4,Privado\n").encode(), json.dumps(payload).encode())
        self.assertEqual(counts["registros"], 3)
        self.assertEqual(counts["cnes_distintos"], 1)
        self.assertEqual(counts["registros_sem_cnes_utilizavel"], 1)
        self.assertEqual(counts["registros_adicionais_para_cnes_repetidos"], 1)
        self.assertEqual(counts["cnes_distintos_por_10_mil"], 1)
        with self.assertRaisesRegex(ValueError, "duplicado"):
            audit((header+"1,123,Centro,01,1,Municipal\n1,234,Leste,02,1,Municipal\n").encode(),
                  json.dumps(payload).encode())
