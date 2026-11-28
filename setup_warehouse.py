"""Install the warehouse dependencies in the project-local virtual environment."""
import argparse
from pathlib import Path
import subprocess
import sys
import venv


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check-only", action="store_true")
    options = parser.parse_args()
    if sys.version_info < (3, 10):
        sys.exit("This project needs Python 3.10 or newer.")
    root = Path(__file__).resolve().parent
    requirements = root / "requirements-warehouse.txt"
    if not requirements.is_file():
        sys.exit("Extract the full project before running setup.")
    print(f"Project: {root}\nPython: {sys.executable}", flush=True)
    if options.check_only:
        return
    env = root / ".venv"
    venv.EnvBuilder(with_pip=True).create(env)
    python = env / "Scripts" / "python.exe"
    subprocess.run([python, "-m", "pip", "install", "-r", requirements], check=True, cwd=root)
    subprocess.run([python, "-m", "pip", "check"], check=True)
    subprocess.run([python, "-c", "import dbt.adapters.duckdb, duckdb; assert duckdb.sql('select 1').fetchone() == (1,)"], check=True)
    subprocess.run([env / "Scripts" / "dbt.exe", "--version"], check=True)
    resolved = subprocess.check_output([python, "-m", "pip", "freeze"], text=True)
    (env / "resolved-versions.txt").write_text(resolved, encoding="utf-8")
    print("Warehouse dependencies ready.")


if __name__ == "__main__":
    main()
