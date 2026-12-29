"""Auditoria do cadastro municipal histórico, sem inferir atendimento ao SUS."""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re

from dados import population

CIDADE = "3550308"
ANO = 2014
CODIGO = re.compile(r"([0-9]{1,7})(?:\.0+)?")
ADMINISTRACOES = {"1": "Municipal", "2": "Estadual", "4": "Privado"}


def audit(cadastro, ibge):
    residents = population(ibge, ANO)[CIDADE]["habitantes"]
    rows = csv.DictReader(io.StringIO(cadastro.decode("cp1252"), newline=""), strict=True)
    required = {"ID", "CNES", "REGIAO5", "CODDIST", "SA_DEPADM", "DEPADM"}
    fields = rows.fieldnames or []
    if not required <= set(fields) or len(set(fields)) != len(fields):
        raise ValueError("Contrato do cadastro municipal incompatível")
    ids, facilities = set(), set()
    by_region, by_admin = Counter(), Counter()
    region_ids = defaultdict(set)
    identified = 0
    mismatch = 0
    for row in rows:
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f"Linha {rows.line_num}: quantidade inválida de campos")
        if not row["ID"].strip() or row["ID"] in ids:
            raise ValueError(f"Linha {rows.line_num}: identificador ausente ou duplicado")
        ids.add(row["ID"])
        region = row["REGIAO5"].strip() or "Sem região"
        admin = row["DEPADM"].strip() or "Sem classificação"
        by_region[region] += 1
        by_admin[admin] += 1
        mismatch += ADMINISTRACOES.get(row["SA_DEPADM"]) != admin
        match = CODIGO.fullmatch(row["CNES"].strip())
        if match and int(match[1]) > 0:
            code = match[1].zfill(7)
            identified += 1
            facilities.add(code)
            region_ids[region].add(code)
    if not ids:
        raise ValueError("Cadastro municipal vazio")
    return dict(ano=ANO, municipio_ibge=CIDADE, habitantes=residents,
                registros=len(ids), registros_com_cnes=identified,
                registros_sem_cnes_utilizavel=len(ids)-identified,
                cnes_distintos=len(facilities), registros_adicionais_para_cnes_repetidos=identified-len(facilities),
                cnes_distintos_por_10_mil=len(facilities)*10000/residents if residents else None,
                administracao_codigo_texto_inconsistente=mismatch,
                registros_por_administracao=dict(sorted(by_admin.items())),
                regioes={name: dict(registros=count, cnes_distintos=len(region_ids[name]))
                         for name, count in sorted(by_region.items())},
                sha256_cadastro=sha256(cadastro).hexdigest(), sha256_ibge=sha256(ibge).hexdigest())


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("cadastro", type=Path)
    cli.add_argument("ibge", type=Path)
    args = cli.parse_args()
    print(json.dumps(audit(args.cadastro.read_bytes(), args.ibge.read_bytes()), indent=2,
                     ensure_ascii=False, allow_nan=False))
