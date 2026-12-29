import json
from pathlib import Path
import unittest

from dados import combine, establishments, population


class ContractsTest(unittest.TestCase):
    def test_join_keeps_missing_distinct_from_zero(self):
        codes = ["3509502", "3550308", "3525904"]
        rows = [{"localidade": {"id": code, "nivel": {"id": "N6"}, "nome": code},
                 "serie": {"2024": "10000"}} for code in codes]
        pop = population(json.dumps([{"id": "9324", "unidade": "Pessoas",
                                      "resultados": [{"series": rows}]}]).encode(), 2024)
        counts = establishments(Path("exemplo-cnes.csv"), "2024-08")
        result = {row["municipio_ibge"]: row for row in combine(pop, counts)}
        self.assertEqual(result["3550308"]["por_10_mil"], 1)
        self.assertEqual(result["3509502"]["por_10_mil"], 0)
        self.assertIsNone(result["3525904"]["por_10_mil"])

    def test_wrong_competence_and_unknown_municipality(self):
        with self.assertRaisesRegex(ValueError, "competência diferente"):
            establishments(Path("exemplo-cnes.csv"), "2024-09")
        with self.assertRaisesRegex(ValueError, "não conciliados"):
            list(combine({}, {"3550308": 1}))
