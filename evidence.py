"""Compare cohort choices and reporting cuts without mixing person-window grains."""
import csv
import sqlite3
from pathlib import Path

ROOT=Path(__file__).resolve().parent
if __name__=="__main__":
    build=ROOT/"build"
    con=sqlite3.connect((build/"healthcare.sqlite").as_uri()+"?mode=ro",uri=True)
    query=(ROOT/"sql/sensitivity.sql").read_text()
    with (build/"sensitivity.csv").open("w",encoding="utf-8",newline="") as stream:
        writer=csv.writer(stream)
        writer.writerow(["cutoff","cohort","age","denominator","numerator","active_pct"])
        for cutoff in (270,360):
            for name,fixed,covered in (("All mature",0,0),("Six full windows",1,0),("Covered at entry",0,1)):
                for row in con.execute(query,dict(cutoff=cutoff,fixed=fixed,covered=covered)):
                    writer.writerow([cutoff,name,*row])
    con.close()
