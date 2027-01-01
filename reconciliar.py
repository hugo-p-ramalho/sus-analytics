"""Compara contagens CNES normalizadas com uma tabulação municipal independente."""
import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path

from dados import establishment_counts, population


def reconcile(cad, ibge, reference, competence, uf):
    cadastro_raw = cad.read_bytes()
    observed = establishment_counts(cadastro_raw, competence)
    pop = {code for code in population(ibge, int(competence[:4])) if code.startswith(uf)}
    if not pop:
        raise ValueError("UF ausente na população")
    expected = {}
    reader = csv.reader(io.StringIO(reference.decode("utf-8-sig"), newline=""), strict=True)
    if next(reader, None) != ["municipio_ibge", "estabelecimentos_sus"]:
        raise ValueError("Cabeçalho da referência incompatível")
    for row in reader:
        if (len(row) != 2 or row[0] not in pop or row[0] in expected
                or not row[1].isascii() or not row[1].isdecimal()):
            raise ValueError(f"Referência inválida na linha {reader.line_num}")
        expected[row[0]] = int(row[1])
    missing_observed = sorted(pop - observed.keys())
    missing_reference = sorted(pop - expected.keys())
    unknown = sorted(observed.keys() - pop)
    differences = [
        {"municipio_ibge": code, "apurado": observed[code], "referencia": expected[code]}
        for code in sorted(observed.keys() & expected.keys()) if observed[code] != expected[code]
    ]
    return dict(competencia=competence, uf=uf, municipios_ibge=len(pop),
                total_apurado=sum(observed.values()), total_referencia=sum(expected.values()),
                sem_cadastro=missing_observed, sem_referencia=missing_reference,
                chaves_invalidas=unknown, divergencias=differences,
                reconciliado=not any((missing_observed, missing_reference, unknown, differences)),
                sha256_cadastro=sha256(cadastro_raw).hexdigest(),
                sha256_ibge=sha256(ibge).hexdigest(),
                sha256_referencia=sha256(reference).hexdigest())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("cadastro", "ibge", "referencia"):
        cli.add_argument(name, type=Path)
    cli.add_argument("--competencia", required=True)
    cli.add_argument("--uf", required=True)
    args = cli.parse_args()
    report = reconcile(args.cadastro, args.ibge.read_bytes(), args.referencia.read_bytes(),
                       args.competencia, args.uf)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["reconciliado"] else 1)
