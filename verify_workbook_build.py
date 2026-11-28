"""Replay the Tableau build in isolation and compare every packaged member."""
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PACKAGE = "Healthcare_Population_Intelligence.twbx"


def main():
    with tempfile.TemporaryDirectory() as folder:
        replay = Path(folder)
        build = replay / "build"
        build.mkdir()
        for script in ("make_workbook.py", "redesign_workbook.py",
                       "build_executive_pilot.py", "build_stakeholder_workbook.py", "premium_tableau.py"):
            shutil.copy2(ROOT / script, replay)
        shutil.copytree(ROOT / "extracts", replay / "extracts")
        with zipfile.ZipFile(ROOT / "build" / PACKAGE) as release:
            for name in release.namelist():
                if name.endswith(".csv") and (ROOT / "build" / Path(name).name).is_file():
                    file = Path(name).name
                    shutil.copy2(ROOT / "build" / file, build / file)
            subprocess.run([sys.executable, str(replay / "make_workbook.py")], check=True)
            (build / "Population_Intelligence.twbx").rename(build / "Population_Intelligence_Baseline.twbx")
            for report in ("clinical.json", "clinical_windows.csv", "run.json"):
                shutil.copy2(ROOT / "build" / report, build / report)
            subprocess.run([sys.executable, str(replay / "build_stakeholder_workbook.py")], check=True)
            with zipfile.ZipFile(build / PACKAGE) as produced:
                if set(release.namelist()) != set(produced.namelist()):
                    raise ValueError("Package members changed")
                for name in release.namelist():
                    original, actual = release.read(name), produced.read(name)
                    if name.endswith(".csv"):
                        original = original.replace(b"\r\n", b"\n")
                        actual = actual.replace(b"\r\n", b"\n")
                    if original != actual:
                        raise ValueError(f"Rebuild mismatch in {name}")
        print("Workbook definition, extracts and aggregate data reproduced successfully.")


if __name__ == "__main__":
    main()
