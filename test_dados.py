from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dados import combine, establishments, population


class ContractsTest(unittest.TestCase):
    def test_cnes_counts_and_hash_use_the_same_read(self):
        from reconciliar import reconcile
        from warehouse import normalized

        code = "3550308"
        rows = [{"localidade": {"id": code, "nivel": {"id": "N6"}, "nome": code},
                 "serie": {"2024": "10000"}}]
        ibge = json.dumps([{"id": "9324", "unidade": "Pessoas",
                           "resultados": [{"series": rows}]}]).encode()
        header = b"cnes,municipio_ibge,competencia,ativo,atende_sus\n"
        initial = header + b"0000001,3550308,2024-08,1,0\n"
        replacement = header + b"0000001,3550308,2024-08,1,1\n"
        reference = b"municipio_ibge,estabelecimentos_sus\n3550308,1\n"
        with TemporaryDirectory() as directory:
            cadastro = Path(directory) / "cadastro.csv"
            cadastro.write_bytes(initial)

            def read_after_replace(path):
                path.write_bytes(replacement)
                return replacement

            with patch.object(Path, "read_bytes", autospec=True,
                              side_effect=read_after_replace) as read:
                meta, facts = normalized(cadastro, ibge, "2024-08", "35")
                read.assert_called_once_with(cadastro)
            self.assertEqual(meta["sha256_cadastro"], sha256(replacement).hexdigest())
            self.assertIn((code, "estabelecimentos_sus", "estabelecimentos", 1), facts)
            cadastro.write_bytes(initial)
            with patch.object(Path, "read_bytes", autospec=True,
                              side_effect=read_after_replace) as read:
                result = reconcile(cadastro, ibge, reference, "2024-08", "35")
                read.assert_called_once_with(cadastro)
            self.assertTrue(result["reconciliado"])
            self.assertEqual(result["sha256_cadastro"], sha256(replacement).hexdigest())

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

    def test_reconciliation_detects_municipal_differences_when_total_matches(self):
        from reconciliar import reconcile

        codes = ("3509502", "3550308")
        rows = [{"localidade": {"id": code, "nivel": {"id": "N6"}, "nome": code},
                 "serie": {"2024": "10000"}} for code in codes]
        ibge = json.dumps([{"id": "9324", "unidade": "Pessoas",
                           "resultados": [{"series": rows}]}]).encode()
        header = b"municipio_ibge,estabelecimentos_sus\n"
        cad = Path("exemplo-cnes.csv")
        exact = reconcile(cad, ibge, header + b"3509502,0\n3550308,1\n", "2024-08", "35")
        self.assertTrue(exact["reconciliado"])
        swapped = reconcile(cad, ibge, header + b"3509502,1\n3550308,0\n", "2024-08", "35")
        self.assertEqual(swapped["total_apurado"], swapped["total_referencia"])
        self.assertEqual(len(swapped["divergencias"]), 2)
        self.assertFalse(swapped["reconciliado"])
        missing = reconcile(cad, ibge, header + b"3550308,1\n", "2024-08", "35")
        self.assertEqual(missing["sem_referencia"], ["3509502"])
        self.assertFalse(missing["reconciliado"])
