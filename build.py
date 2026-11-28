"""Rebuild an independent synthetic operational cohort. Python 3.10+, stdlib only."""
import argparse
import csv
import json
import os
import random
import sqlite3
import statistics
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CHANNELS = ("Self-service", "Referral", "Assisted")
PROGRAMS = ("Lifestyle", "Cardiometabolic")
CUTOFF = 360


def simulate(con, count, seed):
    rng = random.Random(seed)
    totals = [[0, 0, 0] for _ in range(6)]
    statuses = {"covered": 0, "no record": 0, "outside interval": 0}
    event_count = 0
    for first in range(1, count + 1, 5000):
        members, enrollments, intervals, events = [], [], [], []
        for member in range(first, min(count + 1, first + 5000)):
            start = rng.randrange(CUTOFF)
            channel = rng.randrange(3)
            program = rng.choice(PROGRAMS)
            members.append((member, CHANNELS[channel]))
            enrollments.append((member, program, start))
            coverage = rng.random()
            status = "no record" if coverage < .018 else "outside interval" if coverage < .05 else "covered"
            statuses[status] += 1
            if status != "no record":
                intervals.append((member, start + (7 if status == "outside interval" else -14), start + 365))
            propensity = rng.random() * .18
            for age in range(6):
                mature = start + 30 * (age + 1) <= CUTOFF
                totals[age][0] += int(mature)
                if rng.random() >= (.68, .73, .81)[channel] + propensity - age * .075:
                    continue
                observed = 0
                for _ in range(rng.randint(1, 5)):
                    day = start + age * 30 + rng.randrange(30)
                    if day < CUTOFF:
                        events.append((member, day, rng.choice(("check-in", "lesson", "coaching"))))
                        observed += 1
                if mature:
                    totals[age][1] += int(observed > 0)
                    totals[age][2] += observed
        con.executemany("INSERT INTO member VALUES (?,?)", members)
        con.executemany("INSERT INTO enrollment VALUES (?,?,?)", enrollments)
        con.executemany("INSERT INTO eligibility VALUES (?,?,?)", intervals)
        con.executemany("INSERT INTO engagement(member_id,event_day,kind) VALUES (?,?,?)", events)
        event_count += len(events)
    return totals, statuses, event_count


def export(con, query, path):
    cursor = con.execute(query)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([d[0] for d in cursor.description])
        writer.writerows(cursor)


def benchmark(con, n):
    query = "SELECT count(*) FROM engagement WHERE member_id=? AND event_day BETWEEN 0 AND 359"
    ids = [max(1, n*i//7) for i in range(1, 7)]
    results = []
    for indexed in (False, True):
        if indexed:
            con.execute("CREATE INDEX ix_event_member_day ON engagement(member_id,event_day)")
        plan = con.execute("EXPLAIN QUERY PLAN " + query, (ids[0],)).fetchone()[-1]
        counts, times = [], []
        for member in ids:
            start = time.perf_counter()
            counts.append(con.execute(query, (member,)).fetchone()[0])
            times.append(1000 * (time.perf_counter() - start))
        results.append(dict(plan=plan, median_ms=statistics.median(times), counts=counts))
    if results[0]["counts"] != results[1]["counts"]:
        raise ValueError("Index changed lookup results")
    return results


def build(count, seed, output):
    output.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    with tempfile.TemporaryDirectory(dir=output) as temp:
        path = Path(temp)
        db = path / "healthcare.sqlite"
        con = sqlite3.connect(db)
        try:
            con.executescript((ROOT/"sql/schema.sql").read_text())
            expected, coverage, total_events = simulate(con, count, seed)
            perf = benchmark(con, count)
            # The cutoff is a validated integer constant owned by this module.
            con.executescript((ROOT/"sql/cohorts.sql").read_text().replace(":cutoff", str(CUTOFF)))
            actual = con.execute("SELECT sum(mature_members),sum(active_members),sum(events) FROM cohort GROUP BY age ORDER BY age").fetchall()
            expected_nonempty = [tuple(r) for r in expected if r[0]]
            observed = dict(con.execute("SELECT coverage,count(*) FROM reconciliation GROUP BY coverage"))
            tests = dict(cohort_totals=actual == expected_nonempty,
                         coverage_counts=all(observed.get(k,0)==v for k,v in coverage.items()),
                         event_count=total_events==con.execute("SELECT count(*) FROM engagement").fetchone()[0],
                         member_grain=count==con.execute("SELECT count(*) FROM reconciliation").fetchone()[0],
                         foreign_keys=con.execute("PRAGMA foreign_key_check").fetchone() is None,
                         bounds=con.execute("SELECT 1 FROM cohort WHERE active_members>mature_members OR events<active_members").fetchone() is None)
            if not all(tests.values()):
                raise ValueError(tests)
            export(con,"SELECT * FROM cohort ORDER BY program,channel,entry_period,age,coverage",path/"cohort.csv")
            export(con,"SELECT program,coverage,count(*) AS enrollments FROM reconciliation GROUP BY program,coverage ORDER BY program,coverage",path/"eligibility.csv")
            export(con,"WITH rates AS (SELECT age,SUM(active_members)*1.0/SUM(mature_members) AS rate FROM cohort GROUP BY age) SELECT age,rate,rate-LAG(rate) OVER (ORDER BY age) AS change FROM rates ORDER BY age",path/"trajectory.csv")
            con.commit()
        finally:
            con.close()
        report = dict(members=count, events=total_events, seed=seed, cutoff_exclusive=CUTOFF,
                      by_age=expected, coverage=coverage, tests=tests, lookup_benchmark=perf,
                      elapsed_seconds=round(time.perf_counter()-start,2), database_bytes=db.stat().st_size)
        (path/"run.json").write_text(json.dumps(report, indent=2))
        for file in path.iterdir():
            os.replace(file, output/file.name)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--members", type=int, default=500000)
    parser.add_argument("--seed", type=int, default=71)
    parser.add_argument("--output", type=Path, default=ROOT/"build")
    args = parser.parse_args()
    if args.members < 1:
        parser.error("--members must be positive")
    print(json.dumps(build(args.members, args.seed, args.output), indent=2))
