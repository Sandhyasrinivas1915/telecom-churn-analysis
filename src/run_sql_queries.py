"""Stage 5 - Execute sql/03_analysis_queries.sql, save results, and cross-check against pandas.

Run:  python src/run_sql_queries.py   (after python src/load_database.py)
Outputs: outputs/tables/sql/<query>.csv and outputs/reports/SQL_Query_Results.md
"""
import re
import numpy as np
import pandas as pd
from config import ROOT, CLEAN_PATH, TABLE_DIR, REPORT_DIR, SCORED_DIR
from load_database import connect

SQL_OUT = TABLE_DIR / "sql"
SQL_OUT.mkdir(parents=True, exist_ok=True)


def parse_queries(text):
    parts = re.split(r"^-- name: (\w+)\s*$", text, flags=re.M)
    return {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}


def run():
    queries = parse_queries((ROOT / "sql" / "03_analysis_queries.sql").read_text())
    results = {}
    with connect() as conn:
        for name, sql in queries.items():
            df = pd.read_sql_query(sql, conn)
            df.to_csv(SQL_OUT / f"{name}.csv", index=False)
            results[name] = (sql, df)
            print(f"\n--- {name} ---\n{df.to_string(index=False)}")
    cross_check(results)
    write_report(results)


def cross_check(res):
    """Independent pandas recomputation; every SQL answer must match."""
    d = pd.read_csv(CLEAN_PATH); s = pd.read_csv(SCORED_DIR / "customer_risk_scores.csv")
    q1 = res["q1_overall_churn_rate"][1].iloc[0]
    assert q1.total_customers == len(d) and q1.churned_customers == d.ChurnFlag.sum()
    assert round(float(q1.churn_rate_pct), 2) == round(d.ChurnFlag.mean() * 100, 2)
    for qn, col, key in [("q2_churn_by_contract", "Contract", "contract_type"), ("q5_churn_by_payment_method", "PaymentMethod", "payment_method"),
                         ("q3_churn_by_tenure_group", "TenureGroup", "tenure_group")]:
        ref = (d.groupby(col).ChurnFlag.mean() * 100).round(2)
        got = res[qn][1].set_index(key).churn_rate_pct.astype(float)
        assert all(abs(got[k] - ref[k]) < 0.01 for k in ref.index), f"{qn} mismatch"
    q7 = res["q7_monthly_revenue_lost_to_churn"][1].iloc[0]
    assert abs(float(q7.monthly_revenue_lost) - d.loc[d.ChurnFlag == 1, "MonthlyCharges"].sum()) < 0.01
    t = res["q6a_risk_tier_summary"][1].set_index("risk_tier")
    for k, v in s.risk_tier.value_counts().items():
        assert t.loc[k, "customers"] == v, "tier count mismatch"
    p75 = d.MonthlyCharges.quantile(.75); q4 = res["q4a_high_monthly_charge_summary"][1].set_index("high_charge_customer")
    assert q4.loc[True, "customers"] == (d.MonthlyCharges >= p75).sum()
    print("\nCROSS-CHECK PASSED: SQL results match independent pandas calculations.")


def write_report(res):
    lines = ["# SQL Query Results\n", "Executed on PostgreSQL against `telco_churn` (7,043 customers). Results regenerate with `python src/run_sql_queries.py`; "
             "all headline figures were cross-checked against pandas.\n"]
    for name, (sql, df) in res.items():
        lines += [f"## {name}\n", "```sql", sql, "```\n", df.to_markdown(index=False) if hasattr(df, "to_markdown") else df.to_string(index=False), ""]
    (REPORT_DIR / "SQL_Query_Results.md").write_text("\n".join(lines))


if __name__ == "__main__":
    run()
