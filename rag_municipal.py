"""Adaptador do Relatório Anual de Gestão da Saúde de São Paulo de 2024."""
import csv
from hashlib import sha256
import io
import re

SOURCE = "https://dados.prefeitura.sp.gov.br/dataset/relatorio-anual-de-gestao-saude"
RESOURCE = ("https://dados.prefeitura.sp.gov.br/dataset/5b1b34d8-270b-4b59-b06f-1fcf241de33d/"
            "resource/051470c8-d8fc-483f-89d6-48cc0b8e8204/download/"
            "base-de-resultados-dos-indicadores-2024.csv")
DIGEST = "3c6a49f70a2eb2f5692ec66218a5f4cc72aa8699edb12280c195d6862387ca34"
SCOPE = "sp-capital-metas-2024"
NUMERIC = re.compile(r"-?[0-9]+(?:,[0-9]+)?")
TARGETS = {"previsto": "Meta_Prevista_2024", "realizado": "Meta_Realizada_2024"}


def official_report(raw):
    digest = sha256(raw).hexdigest()
    if digest != DIGEST:
        raise ValueError("O arquivo difere da edição oficial de 2024 verificada")
    reader = csv.DictReader(io.StringIO(raw.decode("cp1252"), newline=""), delimiter=";", strict=True)
    facts, definitions = [], {}
    for row in reader:
        code = row["Meta_ID"]
        if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)+", code) or code in definitions:
            raise ValueError(f"Identificador de meta inválido ou duplicado na linha {reader.line_num}")
        unit = row["Indicador_Unidade_de_Medida"]
        definition = dict(titulo=row["Indicador_Descricao"], fonte=row["Indicador_Fonte"],
                          formula=row["Indicador_Forma_de_Calculo"], valores_textuais={})
        definitions[code] = definition
        for kind, field in TARGETS.items():
            raw_value = row[field].strip()
            value = float(raw_value.replace(",", ".")) if NUMERIC.fullmatch(raw_value) else None
            if value is None and raw_value:
                definition["valores_textuais"][kind] = raw_value
            facts.append(("3550308", f"{code}:{kind}", unit, value))
    metadata = dict(ano=2024, natureza="metas_municipais_publicadas",
                    fonte="Secretaria Municipal da Saúde de São Paulo · Relatório Anual de Gestão",
                    fonte_url=SOURCE, arquivo_url=RESOURCE, sha256_cadastro=digest,
                    metas=len(definitions), definicoes=definitions)
    return metadata, facts
