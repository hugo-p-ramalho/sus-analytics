"""Coleta reexecutável dos arquivos públicos da vigilância de dengue em SP."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path
import time
from urllib.request import urlopen

from dengue_sp import IBGE_URL, parse_series


def download(url):
    with urlopen(url, timeout=15) as response:
        return response.read()


def collect(directory):
    directory.mkdir(parents=True, exist_ok=True)
    population = directory / "ibge.json"
    if not population.exists():
        population.write_bytes(download(IBGE_URL))
    codes = [row["D1C"] for row in json.loads(population.read_bytes())[1:]]

    def collect_city(code):
        dest = directory / f"{code}.csv"
        if dest.exists():
            try:
                parse_series(dest.read_bytes(), code)
                return None
            except (OSError, ValueError, csv.Error):
                pass
        url = (f"https://info.dengue.mat.br/api/alertcity?geocode={code}&disease=dengue"
               "&format=csv&ew_start=1&ew_end=52&ey_start=2024&ey_end=2024")
        for attempt in range(3):
            try:
                data = download(url)
                parse_series(data, code)
                staging = dest.with_suffix(".tmp")
                staging.write_bytes(data)
                staging.replace(dest)
                return None
            except (OSError, ValueError, csv.Error):
                if attempt < 2:
                    time.sleep(2 ** attempt)
        return code

    with ThreadPoolExecutor(max_workers=4) as pool:
        return [code for code in pool.map(collect_city, codes) if code is not None]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path)
    args = parser.parse_args()
    failures = collect(args.destino)
    print(json.dumps({"municipios_pendentes": failures}))
    raise SystemExit(bool(failures))
