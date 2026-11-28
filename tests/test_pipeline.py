import csv
import json
import sqlite3
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from build import build
from clinical import analyze


class PipelineTests(unittest.TestCase):
    def test_repeatable_exports(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)
            for variant in ("one","two"):
                build(250,71,path/variant)
            for file in ("cohort.csv","eligibility.csv","trajectory.csv"):
                self.assertEqual((path/"one"/file).read_bytes(),(path/"two"/file).read_bytes())

    def test_temporal_edges_and_zero_activity(self):
        con=sqlite3.connect(":memory:")
        self.addCleanup(con.close)
        con.executescript((ROOT/"sql/schema.sql").read_text())
        for i,day in enumerate((0,0,1,30,31),start=1):
            con.execute("INSERT INTO member VALUES (?, 'Referral')",(i,))
            con.execute("INSERT INTO enrollment VALUES (?, 'Lifestyle', ?)",(i,day))
        con.executescript("""
        INSERT INTO eligibility VALUES (1,-2,0),(1,0,1),(2,-2,0);
        INSERT INTO engagement(member_id,event_day,kind) VALUES
        (1,-1,'test'),(1,0,'test'),(1,29,'test'),(1,30,'test'),(1,60,'test'),(5,31,'test');
        """)
        con.executescript((ROOT/"sql/cohorts.sql").read_text().replace(":cutoff","60"))
        self.assertEqual(dict(con.execute("SELECT member_id,coverage FROM reconciliation"))[2],"outside interval")
        self.assertEqual(con.execute("SELECT age,sum(mature_members),sum(active_members),sum(events) FROM cohort GROUP BY age ORDER BY age").fetchall(),[(0,4,1,2),(1,2,1,1)])

    def test_clinical_window_and_missing_followup(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)
            with zipfile.ZipFile(path/"fixture.zip","w") as z:
                z.writestr("patients.csv","Id,BIRTHDATE\na,1980-01-01\nb,1970-04-01\nc,2020-01-01\n")
                z.writestr("observations.csv","PATIENT,DATE,CODE,UNITS,VALUE\n"+"\n".join(
                    f"{member},{day},29463-7,{unit},{weight}" for member,day,unit,weight in [
                    ("a","2024-01-01","kg",80),("a","2024-01-01","kg",82),("a","2024-03-31","kg",79),
                    ("b","2024-01-02","kg",70),("b","2024-01-03","lb",140),("c","2024-01-02","kg",20)]))
            result=analyze(path/"fixture.zip",path/"result.json")
            self.assertEqual([result[k] for k in ("adult_baselines","paired","without_followup","invalid_adult_weights","median_paired_change_kg")],[2,1,1,1,-2])
