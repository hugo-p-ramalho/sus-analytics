"""Validação e agregação do recorte estadual InfoDengue/SIDRA de 2024."""
from collections import Counter
import csv
from hashlib import sha256
import io
import json
import re

SCOPE = "sp-dengue-2024"
IBGE_URL = "https://apisidra.ibge.gov.br/values/t/6579/n6/in%20n3%2035/v/9324/p/2024"
WEEKS = {f"2024{week:02d}" for week in range(1, 53)}


def parse_series(raw, code):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    if not {"SE", "id", "casos"} <= set(reader.fieldnames or ()):
        raise ValueError("Colunas obrigatórias ausentes")
    result = {}
    for row in reader:
        week, count = row["SE"], row["casos"]
        if (week not in WEEKS or week in result or not row["id"].startswith(code + week)
                or not re.fullmatch(r"[0-9]+", count)):
            raise ValueError("Semana, município ou contagem inválida")
        result[week] = int(count)
    if result.keys() != WEEKS:
        raise ValueError("Série semanal incompleta")
    return result


def dengue_snapshot(directory, ibge_raw):
    population = {}
    for row in json.loads(ibge_raw)[1:]:
        code = row["D1C"]
        if (not re.fullmatch(r"35[0-9]{5}", code) or code in population
                or row["D2C"] != "9324" or row["D3C"] != "2024" or int(row["V"]) <= 0):
            raise ValueError("População SIDRA incompatível com o recorte")
        population[code] = int(row["V"])
    if len(population) != 645:
        raise ValueError("Esperados os 645 municípios paulistas no SIDRA")

    statewide, facts, hashes, problems = Counter(), [], {}, {}
    for code, residents in sorted(population.items()):
        try:
            raw = (directory / f"{code}.csv").read_bytes()
            series = parse_series(raw, code)
        except (OSError, ValueError, csv.Error) as exc:
            problems[code] = "arquivo ausente ou ilegível" if isinstance(exc, OSError) else str(exc)
            continue
        hashes[code] = sha256(raw).hexdigest()
        statewide.update(series)
        count = sum(series.values())
        facts.extend([(code, "notificacoes_2024", "notificações", count),
                      (code, "notificacoes_por_100_mil", "notificações / 100 mil habitantes",
                       100_000 * count / residents)])
    if not facts:
        raise ValueError("Nenhum município com série semanal válida")
    if not problems:
        total = sum(statewide.values())
        facts.extend([("35", "notificacoes_2024", "notificações", total),
                      ("35", "notificacoes_por_100_mil", "notificações / 100 mil habitantes",
                       100_000 * total / sum(population.values()))])
        facts.extend(("35", f"notificacoes_SE_{week}", "notificações", statewide[week])
                     for week in sorted(WEEKS))
    metadata = dict(ano=2024, natureza="vigilancia_dengue",
                    fonte="InfoDengue e IBGE/SIDRA", fonte_url="https://info.dengue.mat.br/",
                    municipios_validos=len(hashes), municipios_previstos=len(population),
                    semanas_por_municipio=len(WEEKS), cobertura_completa=not problems,
                    pendencias=problems, sha256_ibge=sha256(ibge_raw).hexdigest(),
                    sha256_por_municipio=hashes)
    return metadata, facts
