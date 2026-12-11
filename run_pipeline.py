"""Run the whole project end to end.

    python run_pipeline.py              # cleaning -> EDA -> modelling -> dashboard data
    python run_pipeline.py --with-db    # ... plus PostgreSQL load and SQL queries (needs a running server)

Each step is a script in src/ and fails loudly (non-zero exit) if its validation checks fail.
"""
import subprocess
import sys
import time
from pathlib import Path

SRC = Path(__file__).resolve().parent / "src"
STEPS = [("Stage 2  data cleaning + validation", "data_cleaning.py"),
         ("Stage 3  exploratory data analysis", "eda.py"),
         ("Stage 4  modelling + risk scoring", "modeling.py"),
         ("Stage 6  dashboard data", "prepare_dashboard_data.py")]
DB_STEPS = [("Stage 5  load PostgreSQL", "load_database.py"), ("Stage 5  run SQL queries + cross-check", "run_sql_queries.py")]


def main():
    steps = STEPS + (DB_STEPS if "--with-db" in sys.argv else [])
    for label, script in steps:
        t0 = time.time()
        print(f"\n=== {label} ({script}) ===", flush=True)
        r = subprocess.run([sys.executable, script], cwd=SRC, capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stdout[-2000:], r.stderr[-3000:]); sys.exit(f"FAILED: {script}")
        last = [l for l in r.stdout.strip().splitlines() if l.strip()][-1:] or [""]
        print(f"OK in {time.time() - t0:.0f}s | {last[0][:150]}")
    print("\nPipeline complete.")


if __name__ == "__main__":
    main()
