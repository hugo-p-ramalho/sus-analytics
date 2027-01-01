"""Contratos de população municipal IBGE e estabelecimentos normalizados."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re

CODE = re.compile(r"[0-9]{7}")
CNES = re.compile(r"[0-9]{7}")
MONTH = re.compile(r"[0-9]{4}-(?:0[1-9]|1[0-2])")


def population(raw, year):
    data = json.loads(raw)
    if len(data) != 1 or str(data[0]["id"]) != "9324" or data[0]["unidade"] != "Pessoas":
        raise ValueError("Variável de população incompatível")
    result = {}
    for block in data[0]["resultados"]:
        for row in block["series"]:
            local = row["localidade"]
            code = local["id"]
            if local["nivel"]["id"] != "N6" or not CODE.fullmatch(code) or code in result:
                raise ValueError("Localidade inválida ou duplicada")
            value = row["serie"].get(str(year))
            # SIDRA uses nonnumeric markers for unavailable observations.
            count = int(value) if isinstance(value, str) and value.isdecimal() else None
            result[code] = dict(municipio=local["nome"], habitantes=count)
    if not result or not any(item["habitantes"] for item in result.values()):
        raise ValueError("Nenhuma população positiva para o ano")
    return result


def establishments(path, competence):
    return establishment_counts(path.read_bytes(), competence)


def establishment_counts(raw, competence):
    wanted = {"cnes", "municipio_ibge", "competencia", "ativo", "atende_sus"}
    if not MONTH.fullmatch(competence):
        raise ValueError("Competência deve seguir AAAA-MM")
    seen, counts = set(), Counter()
    with io.StringIO(raw.decode("utf-8-sig"), newline="") as source:
        rows = csv.DictReader(source, strict=True)
        fields = rows.fieldnames or []
        if len(fields) != len(wanted) or set(fields) != wanted:
            raise ValueError("Cabeçalho CNES normalizado incompatível")
        for row in rows:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Linha {rows.line_num}: quantidade inválida de campos")
            if row["competencia"] != competence:
                raise ValueError(f"Linha {rows.line_num}: competência diferente")
            if (not CNES.fullmatch(row["cnes"]) or not CODE.fullmatch(row["municipio_ibge"])
                    or row["ativo"] not in {"0", "1"} or row["atende_sus"] not in {"0", "1"}):
                raise ValueError(f"Linha {rows.line_num}: registro incompatível")
            if row["cnes"] in seen:
                raise ValueError("Estabelecimento duplicado na competência")
            seen.add(row["cnes"])
            counts[row["municipio_ibge"]] += int(row["ativo"] == row["atende_sus"] == "1")
    if not seen:
        raise ValueError("CNES normalizado vazio")
    return counts


def combine(pop, counts):
    unknown = set(counts) - pop.keys()
    if unknown:
        raise ValueError(f"Municípios não conciliados: {len(unknown)}")
    for code, item in sorted(pop.items()):
        n, residents = counts.get(code), item["habitantes"]
        rate = 10_000 * n/residents if n is not None and residents else None
        yield dict(municipio_ibge=code, **item, estabelecimentos_sus=n, por_10_mil=rate)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("ibge", type=Path)
    cli.add_argument("--ano", type=int, required=True)
    cli.add_argument("--uf-ibge", help="Código de dois dígitos")
    args = cli.parse_args()
    raw = args.ibge.read_bytes()
    pop = population(raw, args.ano)
    if args.uf_ibge:
        pop = {key: item for key, item in pop.items() if key.startswith(args.uf_ibge)}
    print(json.dumps(dict(ano=args.ano, uf_ibge=args.uf_ibge, sha256_ibge=sha256(raw).hexdigest(),
                          registros=len(pop), com_populacao=sum(x["habitantes"] is not None for x in pop.values()),
                          soma_habitantes=sum(x["habitantes"] or 0 for x in pop.values())),
                     indent=2))
