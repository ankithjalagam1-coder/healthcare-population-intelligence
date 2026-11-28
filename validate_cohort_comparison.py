"""Reconcile the packaged cohort scenarios against the dbt member-window model."""
import csv
import io
import json
import math
import zipfile
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
RULES = ("All mature", "Six full windows", "Covered at entry")


def main():
    with zipfile.ZipFile(BUILD / "Population_Intelligence.twbx") as package:
        records = list(csv.DictReader(io.StringIO(package.read("Data/sensitivity.csv").decode())))
        if package.read("Data/Extracts/sensitivity.hyper") != (ROOT / "extracts/sensitivity.hyper").read_bytes():
            raise ValueError("Packaged extract differs from validated source")
    reference = {(int(r["cutoff"]), r["cohort"], int(r["age"])): r for r in records}
    if len(reference) != len(records) or len(records) != 36:
        raise ValueError("Expected 36 unique reporting day, cohort, and window combinations")
    with duckdb.connect(str(BUILD / "population.duckdb"), read_only=True) as warehouse:
        for cutoff in (270, 360):
            for rule in RULES:
                rows = warehouse.execute("""
                    SELECT w.age, count(*), count(*) FILTER (WHERE w.events > 0)
                    FROM member_windows w JOIN coverage c USING (member_id)
                    WHERE c.start_day + (w.age + 1) * 30 <= ?
                      AND (? <> 'Six full windows' OR c.start_day + 180 <= ?)
                      AND (? <> 'Covered at entry' OR c.coverage = 'covered')
                    GROUP BY w.age ORDER BY w.age
                """, [cutoff, rule, cutoff, rule]).fetchall()
                if [r[0] for r in rows] != list(range(6)):
                    raise ValueError(f"Missing windows for {cutoff}, {rule}")
                for age, denominator, numerator in rows:
                    row = reference[cutoff, rule, age]
                    if (denominator, numerator) != (int(row["denominator"]), int(row["numerator"])) or not math.isclose(100 * numerator / denominator, float(row["active_pct"])):
                        raise ValueError(f"Disagreement at day {cutoff}, {rule}, window {age}")
    evidence = {"result": "passed", "source": "DuckDB dbt member_windows joined to coverage",
                "reporting_days": [270, 360], "cohort_rules": RULES, "validated_cells": len(records),
                "metrics": ["observed members", "active members", "active percent"]}
    (BUILD / "cohort_comparison_validation.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print("All 36 cohort-window cells matched the warehouse.")


if __name__ == "__main__":
    main()
