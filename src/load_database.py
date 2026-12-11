"""Stage 5 - Load the cleaned + scored data into PostgreSQL.

Steps: merge clean data with risk scores -> create schema (sql/01_schema.sql) -> COPY into the staging
table -> populate normalised tables (sql/02_load_data.sql) -> validate row counts.

Connection settings come from environment variables (defaults shown):
  PGHOST=localhost PGPORT=5432 PGDATABASE=telco_churn PGUSER=churn_user PGPASSWORD=churn_pass
Run:  python src/load_database.py
"""
import os
import pandas as pd
import psycopg2
from config import ROOT, CLEAN_PATH, SCORED_DIR

LOAD_CSV = ROOT / "data" / "processed" / "telco_db_load.csv"


def connect():
    return psycopg2.connect(host=os.getenv("PGHOST", "localhost"), port=os.getenv("PGPORT", "5432"),
                            dbname=os.getenv("PGDATABASE", "telco_churn"), user=os.getenv("PGUSER", "churn_user"),
                            password=os.getenv("PGPASSWORD", "churn_pass"))


def build_load_csv():
    clean = pd.read_csv(CLEAN_PATH)
    scores = pd.read_csv(SCORED_DIR / "customer_risk_scores.csv")[["customerID", "churn_probability", "risk_tier", "revenue_at_risk"]]
    merged = clean.merge(scores, on="customerID", how="inner", validate="one_to_one")
    assert len(merged) == len(clean) == 7043, "customers lost in merge"
    merged.to_csv(LOAD_CSV, index=False)
    return merged


def main():
    merged = build_load_csv()
    with connect() as conn, conn.cursor() as cur:
        cur.execute((ROOT / "sql" / "01_schema.sql").read_text())
        with open(LOAD_CSV) as f:
            cur.copy_expert("COPY stg_telco FROM STDIN WITH (FORMAT csv, HEADER true)", f)
        cur.execute((ROOT / "sql" / "02_load_data.sql").read_text())
        counts = {}
        for t in ["stg_telco", "customers", "services", "billing", "churn_status", "churn_risk_scores"]:
            cur.execute(f"SELECT COUNT(*) FROM {t}"); counts[t] = cur.fetchone()[0]
        print("Row counts:", counts)
        assert all(v == len(merged) for v in counts.values()), "row count mismatch"
        cur.execute("SELECT COUNT(*) FROM v_customer_360"); n = cur.fetchone()[0]
        assert n == len(merged), "view row count mismatch"
        print("v_customer_360 rows:", n, "| load validated.")


if __name__ == "__main__":
    main()
