"""Create columnar raw tables from the validated build when DuckDB is available."""
import csv
import sqlite3
import tempfile
from pathlib import Path

import duckdb

ROOT=Path(__file__).resolve().parent
tables=("member","enrollment","eligibility","engagement","period")
if __name__ == "__main__":
    raw=ROOT/"build"/"raw"
    raw.mkdir(parents=True,exist_ok=True)
    src=sqlite3.connect((ROOT/"build"/"healthcare.sqlite").as_uri()+"?mode=ro",uri=True)
    target=duckdb.connect()
    with tempfile.TemporaryDirectory(dir=raw) as temp:
        for table in tables:
            cur=src.execute(f"SELECT * FROM {table}")
            scratch=Path(temp)/f"{table}.csv"
            with scratch.open("w",newline="",encoding="utf-8") as stream:
                writer=csv.writer(stream)
                writer.writerow([d[0] for d in cur.description])
                writer.writerows(cur)
            relation=target.read_csv(str(scratch),header=True)
            parquet=Path(temp)/f"{table}.parquet"
            relation.write_parquet(str(parquet))
            actual=target.read_parquet(str(parquet)).count("*").fetchone()[0]
            if actual!=src.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]:
                raise ValueError(f"Row count mismatch for {table}")
            parquet.replace(raw/parquet.name)
    target.close()
    src.close()
