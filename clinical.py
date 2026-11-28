"""Paired adult body weight at 90–180 days after a synthetic index observation."""
import argparse
import csv
import hashlib
import io
import json
import math
import statistics
import zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path


def rows(archive, basename, required):
    matches = [name for name in archive.namelist() if name.split("/")[-1].lower() == basename]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one {basename}")
    with archive.open(matches[0]) as raw, io.TextIOWrapper(raw, encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if not set(required) <= set(reader.fieldnames or []):
            raise ValueError(f"Missing columns in {basename}")
        yield from reader


def analyze(source, output):
    series = defaultdict(lambda: defaultdict(list))
    rejected = 0
    with zipfile.ZipFile(source) as archive:
        births = {}
        for row in rows(archive, "patients.csv", ["Id","BIRTHDATE"]):
            if not row["Id"] or row["Id"] in births:
                raise ValueError("Empty or duplicate patient identity")
            births[row["Id"]] = date.fromisoformat(row["BIRTHDATE"])
        for row in rows(archive,"observations.csv",["CODE","PATIENT","DATE","UNITS","VALUE"]):
            if row["CODE"] != "29463-7":
                continue
            born = births[row["PATIENT"]]
            day = date.fromisoformat(row["DATE"][:10])
            years = day.year-born.year-((day.month,day.day)<(born.month,born.day))
            if years < 18:
                continue
            try:
                weight = float(row["VALUE"])
            except ValueError:
                weight = math.nan
            if row["UNITS"] != "kg" or not math.isfinite(weight) or weight<=0:
                rejected += 1
                continue
            series[row["PATIENT"]][day].append(weight)
    pairs = []
    for daily in series.values():
        index = min(daily)
        follow = [d for d in daily if 90 <= (d-index).days <= 180]
        if follow:
            day = min(follow, key=lambda d: (abs((d-index).days-135),d))
            pairs.append(statistics.median(daily[day])-statistics.median(daily[index]))
    result = dict(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                  patients=len(births),adult_baselines=len(series),paired=len(pairs),
                  without_followup=len(series)-len(pairs),invalid_adult_weights=rejected,
                  median_paired_change_kg=statistics.median(pairs) if pairs else None)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,indent=2))
    return result


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("zip",type=Path)
    parser.add_argument("--output",type=Path,default=Path("build/clinical.json"))
    args=parser.parse_args()
    print(analyze(args.zip,args.output))
