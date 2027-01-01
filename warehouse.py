"""Data mart local de indicadores agregados e snapshots reproduzíveis."""
import argparse
from contextlib import closing
import csv
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from auditar_municipal import audit, CIDADE
from dados import combine, establishment_counts, population
from rag_municipal import SCOPE, official_report
from dengue_sp import SCOPE as DENGUE_SCOPE, dengue_snapshot

SCHEMA = """
CREATE TABLE IF NOT EXISTS snapshot(
  versao TEXT PRIMARY KEY,
  recorte TEXT NOT NULL,
  metadados TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS indicador(
  versao TEXT NOT NULL REFERENCES snapshot(versao),
  territorio TEXT NOT NULL,
  indicador TEXT NOT NULL,
  unidade TEXT NOT NULL,
  valor REAL,
  PRIMARY KEY(versao, territorio, indicador)
);
CREATE TABLE IF NOT EXISTS ativo(
  recorte TEXT PRIMARY KEY,
  versao TEXT NOT NULL REFERENCES snapshot(versao)
);
"""


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def _set_active(db, scope, version):
    db.execute("INSERT INTO ativo VALUES (?,?) ON CONFLICT(recorte) DO UPDATE "
               "SET versao=excluded.versao", (scope, version))


def publish(path, scope, metadata, facts):
    rows = sorted(facts)
    version = sha256(encode([scope, metadata, rows]).encode()).hexdigest()
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript(SCHEMA)
        db.execute("BEGIN IMMEDIATE")
        inserted = db.execute("INSERT OR IGNORE INTO snapshot VALUES (?,?,?)",
                              (version, scope, encode(metadata))).rowcount
        if inserted:
            db.executemany("INSERT INTO indicador VALUES (?,?,?,?,?)",
                           ((version, *row) for row in rows))
        _set_active(db, scope, version)
    return version


def reactivate(path, scope, version):
    """Restore an existing version without changing its data or other recortes."""
    uri = path.resolve().as_uri() + "?mode=rw"
    with closing(sqlite3.connect(uri, uri=True)) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        found = db.execute("SELECT 1 FROM snapshot WHERE recorte=? AND versao=?",
                           (scope, version)).fetchone()
        if found is None:
            raise ValueError("Recorte ou versão inexistente")
        _set_active(db, scope, version)
    return version


def municipal(cadastro, ibge):
    report = audit(cadastro, ibge)
    if sum(row["registros"] for row in report["regioes"].values()) != report["registros"]:
        raise ValueError("Total regional divergente")
    facts = [(CIDADE, metric, unit, report[metric]) for metric, unit in
             (("registros", "linhas"), ("cnes_distintos", "códigos"),
              ("habitantes", "pessoas"), ("cnes_distintos_por_10_mil", "códigos / 10 mil habitantes"))]
    for region, row in report["regioes"].items():
        facts.extend((f"{CIDADE}/{region}", metric, unit, row[metric])
                     for metric, unit in (("registros", "linhas"), ("cnes_distintos", "códigos")))
    metadata = dict(ano=2014, natureza="cadastro_municipal_historico",
                    fonte="Prefeitura de São Paulo e IBGE",
                    sha256_cadastro=report["sha256_cadastro"], sha256_ibge=report["sha256_ibge"])
    return metadata, facts


def normalized(path, raw, competence, uf):
    year = int(competence[:4])
    pop = population(raw, year)
    if uf is not None:
        pop = {key: value for key, value in pop.items() if key.startswith(uf)}
    if not pop:
        raise ValueError("Recorte sem população cadastrada")
    cadastro_raw = path.read_bytes()
    counts = establishment_counts(cadastro_raw, competence)
    facts = []
    for row in combine(pop, counts):
        facts.extend((row["municipio_ibge"], metric, unit, row[metric]) for metric, unit in
                     (("habitantes", "pessoas"), ("estabelecimentos_sus", "estabelecimentos"),
                      ("por_10_mil", "estabelecimentos / 10 mil habitantes")))
    metadata = dict(ano=year, competencia=competence, uf_ibge=uf, natureza="csv_fornecido",
                    sha256_cadastro=sha256(cadastro_raw).hexdigest(), sha256_ibge=sha256(raw).hexdigest())
    return metadata, facts


def backup(path, destination):
    """Copy a consistent SQLite snapshot and expose it only after validation."""
    uri = path.resolve().as_uri() + "?mode=ro"
    with TemporaryDirectory(dir=destination.parent) as directory:
        staging = Path(directory) / "backup.db"
        with closing(sqlite3.connect(uri, uri=True)) as source, \
                closing(sqlite3.connect(staging)) as target:
            source.backup(target)
            if target.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("Backup com falha de integridade")
            if target.execute("PRAGMA foreign_key_check").fetchone() is not None:
                raise ValueError("Backup com referências inconsistentes")
        if not list_scopes(staging):
            raise ValueError("Backup sem recortes ativos")
        destination.hardlink_to(staging)


def list_scopes(path):
    uri = path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        return [row[0] for row in db.execute("SELECT recorte FROM ativo ORDER BY recorte")]

def _query(path, scope, version, territory=None, limit=None, offset=0):
    uri = path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        if version is None:
            row = db.execute(
                "SELECT snapshot.versao, metadados FROM ativo JOIN snapshot USING(versao) "
                "WHERE ativo.recorte=?", (scope,)).fetchone()
        else:
            row = db.execute(
                "SELECT versao, metadados FROM snapshot WHERE recorte=? AND versao=?",
                (scope, version)).fetchone()
        if row is None:
            raise ValueError("Recorte inexistente")
        version, metadata = row
        condition = "WHERE versao=?"
        parameters = (version,)
        if territory is not None:
            condition += " AND territorio=?"
            parameters += (territory,)
        sql = ("SELECT territorio,indicador,unidade,valor FROM indicador "
               f"{condition} ORDER BY territorio,indicador")
        if limit is not None:
            total = db.execute(f"SELECT COUNT(*) FROM indicador {condition}", parameters).fetchone()[0]
            results = (db.execute(sql + " LIMIT ? OFFSET ?", (*parameters, limit, offset)).fetchall()
                       if offset < total else [])
        else:
            results = db.execute(sql, parameters).fetchall()
            total = len(results)
    return version, json.loads(metadata), total, results


def query(path, scope, version=None):
    version, metadata, _, results = _query(path, scope, version)
    return version, metadata, results


def query_page(path, scope, version=None, territory=None, limit=100, offset=0):
    if limit < 1 or offset < 0:
        raise ValueError("Paginação inválida")
    return _query(path, scope, version, territory, limit, offset)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--banco", type=Path, required=True)
    actions = cli.add_subparsers(dest="action", required=True)
    hist = actions.add_parser("piloto")
    hist.add_argument("cadastro", type=Path)
    hist.add_argument("ibge", type=Path)
    rag = actions.add_parser("metas-sp-2024")
    rag.add_argument("relatorio", type=Path)
    dengue = actions.add_parser("dengue-sp-2024")
    dengue.add_argument("series", type=Path)
    dengue.add_argument("ibge", type=Path)
    custom = actions.add_parser("importar")
    custom.add_argument("cadastro", type=Path)
    custom.add_argument("ibge", type=Path)
    custom.add_argument("--competencia", required=True)
    custom.add_argument("--uf")
    export = actions.add_parser("exportar")
    export.add_argument("recorte")
    export.add_argument("saida", type=Path)
    copy = actions.add_parser("backup")
    copy.add_argument("saida", type=Path)
    restore = actions.add_parser("reativar")
    restore.add_argument("recorte")
    restore.add_argument("versao")
    args = cli.parse_args()
    if args.action == "piloto":
        meta, rows = municipal(args.cadastro.read_bytes(), args.ibge.read_bytes())
        print(publish(args.banco, "sp-capital-2014", meta, rows))
    elif args.action == "metas-sp-2024":
        meta, rows = official_report(args.relatorio.read_bytes())
        print(publish(args.banco, SCOPE, meta, rows))
    elif args.action == "dengue-sp-2024":
        meta, rows = dengue_snapshot(args.series, args.ibge.read_bytes())
        print(publish(args.banco, DENGUE_SCOPE, meta, rows))
    elif args.action == "importar":
        meta, rows = normalized(args.cadastro, args.ibge.read_bytes(), args.competencia, args.uf)
        print(publish(args.banco, f"csv-{args.uf or 'br'}-{args.competencia}", meta, rows))
    elif args.action == "backup":
        backup(args.banco, args.saida)
    elif args.action == "reativar":
        try:
            print(reactivate(args.banco, args.recorte, args.versao))
        except (ValueError, sqlite3.Error) as exc:
            cli.error(f"Não foi possível reativar: {exc}")
    else:
        version, _, rows = query(args.banco, args.recorte)
        with args.saida.open("x", encoding="utf-8", newline="") as output:
            writer = csv.writer(output)
            writer.writerow(("versao","territorio","indicador","unidade","valor"))
            writer.writerows((version, *row) for row in rows)
