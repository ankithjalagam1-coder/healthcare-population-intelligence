"""Reconcile the clinical importer against a SQL implementation over the original CSVs."""
import argparse
import csv
import json
import math
import sqlite3
import statistics
import zipfile
from pathlib import Path
from clinical import analyze, rows


class Median:
    def __init__(self):
        self.values = []

    def step(self, value):
        if value is not None:
            self.values.append(value)

    def finalize(self):
        return statistics.median(self.values) if self.values else None


def audit(source, out):
    reference = analyze(source, out / "clinical.json")
    con = sqlite3.connect(":memory:")
    con.create_aggregate("median", 1, Median)
    con.executescript("""
        CREATE TABLE patient(id TEXT PRIMARY KEY, birth TEXT NOT NULL);
        CREATE TABLE weight(id TEXT, day TEXT, kg REAL);
    """)
    with zipfile.ZipFile(source) as archive:
        con.executemany("INSERT INTO patient VALUES (?,?)",
                        ((r["Id"],r["BIRTHDATE"]) for r in rows(archive,"patients.csv",["Id","BIRTHDATE"])))
        for r in rows(archive,"observations.csv",["PATIENT","DATE","CODE","VALUE","UNITS"]):
            if r["CODE"] != "29463-7" or r["UNITS"] != "kg":
                continue
            try:
                value = float(r["VALUE"])
            except ValueError:
                continue
            if math.isfinite(value) and value > 0:
                con.execute("INSERT INTO weight VALUES (?,?,?)",(r["PATIENT"],r["DATE"][:10],value))
    con.executescript("""
        CREATE TABLE daily AS SELECT w.id,w.day,median(w.kg) AS kg
        FROM weight w JOIN patient p ON w.id=p.id
        WHERE w.day >= date(p.birth,'+18 years') GROUP BY w.id,w.day;
        CREATE INDEX daily_id_day ON daily(id,day);
        CREATE TABLE baseline AS SELECT d.* FROM daily d
        JOIN (SELECT id,min(day) AS day FROM daily GROUP BY id) b USING(id,day);
    """)
    stats = []
    for lo,hi in [(90,180),(90,365)]:
        change = [x[0] for x in con.execute("""
            WITH choices AS (
                SELECT b.id,d.kg-b.kg AS change,row_number() OVER (
                    PARTITION BY b.id ORDER BY abs(julianday(d.day)-julianday(b.day)-?),d.day
                ) AS rn FROM baseline b JOIN daily d ON d.id=b.id
                WHERE julianday(d.day)-julianday(b.day) BETWEEN ? AND ?)
            SELECT change FROM choices WHERE rn=1
        """,((lo+hi)/2,lo,hi))]
        n = con.execute("SELECT count(*) FROM baseline").fetchone()[0]
        stats.append(dict(window=f"{lo}-{hi} days", baselines=n, paired=len(change),
                          unpaired=n-len(change),median_change_kg=statistics.median(change) if change else None,
                          lower=sum(x<0 for x in change),same=sum(x==0 for x in change),higher=sum(x>0 for x in change)))
    primary=stats[0]
    if any(primary[a] != reference[b] for a,b in
           [("paired","paired"),("baselines","adult_baselines"),("unpaired","without_followup"),("median_change_kg","median_paired_change_kg")]):
        raise ValueError("Independent SQL reconciliation failed")
    for name, header, records in [
        ("clinical_windows",list(primary),[list(r.values()) for r in stats]),
        ("clinical_ascertainment",["status","patients"],[("No adult baseline",reference["patients"]-n),("Baseline only in primary analysis",primary["unpaired"]),("Paired at 90-180 days",primary["paired"])]),
        ("clinical_change",["direction","patients"],[(s,primary[k]) for s,k in [("Lower weight","lower"),("Same weight","same"),("Higher weight","higher")]])]:
        with (out/(name+".csv")).open("w",newline="",encoding="utf-8") as stream:
            writer=csv.writer(stream); writer.writerow(header); writer.writerows(records)
    con.close()
    print(json.dumps(stats,indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    parser.add_argument("--out",type=Path,default=Path("build"))
    args=parser.parse_args()
    audit(args.source,args.out)
