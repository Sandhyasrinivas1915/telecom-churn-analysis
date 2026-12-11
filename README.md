# Telecom Customer Churn Analysis

An end-to-end data analytics project: find out **why telecom customers leave**, **predict who is at risk**, store the results in **PostgreSQL**, and deliver a **Power BI** dashboard with evidence-based retention recommendations.

> **Dataset:** [Telco Customer Churn (Kaggle, IBM sample data)](https://www.kaggle.com/datasets/blastchar/telco-customer-churn) - 7,043 customers, 21 columns.
> The copy in `data/raw/` has the identical schema. To use your own Kaggle download, replace `data/raw/Telco-Customer-Churn.csv` and rerun the pipeline.

## Headline results (all computed from the data)

| | |
|---|---|
| Overall churn | **26.54%** (1,869 of 7,043) |
| Monthly revenue lost to churn | **$139,131** (30.5% of monthly revenue; about $1.67M annualised) |
| Highest-churn contract | Month-to-month **42.71%** (one year 11.27%, two year 2.83%); 88.6% of all churners |
| Tenure | 47.44% churn in months 0-12 vs 9.51% after 48 months |
| Other hot spots | Fiber optic 41.89%, electronic check 45.29%, seniors 41.68% |
| Riskiest segment | Month-to-month + fiber + no tech support: **57.52%** churn (1,796 customers) |
| Model (Random Forest, test set) | ROC-AUC **0.846**, recall **0.794**, precision 0.530, F1 0.636 (majority-class accuracy baseline 0.735) |
| Risk tiers (observed churn) | Low **8.9%** / Medium **35.8%** / High **64.3%**; High = 23.4% of customers, 56.7% of churners |
| Actionable list | 588 active High-risk customers (all month-to-month), $44,920/month |

Read the full story in [`outputs/reports/Final_Project_Report.md`](outputs/reports/Final_Project_Report.md) (PDF copy alongside) and the chart-by-chart [`EDA_Report.md`](outputs/reports/EDA_Report.md).

## Project structure

```
telecom-churn-analysis/
├── README.md
├── requirements.txt
├── run_pipeline.py              # one command: cleaning -> EDA -> model -> dashboard data (-> SQL with --with-db)
├── data/
│   ├── raw/                     # original CSV (never modified)
│   └── processed/               # telco_clean.csv, telco_db_load.csv
├── src/
│   ├── config.py                # paths, constants, colours
│   ├── data_cleaning.py         # Stage 2: cleaning + validation assertions
│   ├── eda.py                   # Stage 3: nine analyses, figures, tables
│   ├── modeling.py              # Stage 4: models, evaluation, risk scoring
│   ├── load_database.py         # Stage 5: load PostgreSQL
│   ├── run_sql_queries.py       # Stage 5: run queries + cross-check against pandas
│   └── prepare_dashboard_data.py# Stage 6: Power BI data + expected KPIs + preview
├── notebooks/Telecom_Churn_Analysis.ipynb   # executed notebook covering every stage
├── sql/
│   ├── 01_schema.sql  02_load_data.sql  03_analysis_queries.sql
│   └── telco_churn_dump.sql     # full database dump (restore without Python)
├── models/churn_model.joblib    # calibrated Random Forest + thresholds
├── dashboard/                   # Power BI data model, DAX, theme, build guide, expected KPIs
└── outputs/
    ├── figures/                 # 17 PNG charts
    ├── tables/                  # every number quoted in the reports (CSV/JSON)
    ├── scored/customer_risk_scores.csv   # probability + risk tier per customer
    └── reports/                 # EDA_Report, Final_Project_Report, SQL_Query_Results
```

## Setup

Requires Python 3.10+ (developed on 3.12) and, for the database stage, PostgreSQL 14+.

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run_pipeline.py                                  # ~2 minutes (modelling dominates)
jupyter notebook notebooks/Telecom_Churn_Analysis.ipynb
```

### Database (PostgreSQL)

```bash
createuser churn_user --pwprompt        # password used by the scripts: churn_pass (or set PGPASSWORD)
createdb telco_churn --owner churn_user
python run_pipeline.py --with-db        # loads the data and runs/cross-checks all queries
```

Connection settings come from the standard environment variables `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER`, `PGPASSWORD`.
To restore the finished database without Python: `psql -d telco_churn -f sql/telco_churn_dump.sql`.
MySQL users: the schema uses standard SQL except `BOOLEAN` conversions, `FILTER`, `percentile_cont` and `::` casts, which need small rewrites.

Schema: `customers` 1-1 `services`, `billing`, `churn_status`, `churn_risk_scores` (all keyed by `customer_id`), plus view `v_customer_360`.

### Power BI

`.pbix` files can only be authored in Power BI Desktop, so this is the one manual step. Follow [`dashboard/PowerBI_Build_Guide.md`](dashboard/PowerBI_Build_Guide.md) (about an hour). It includes the data files, all DAX measures, a theme, a three-page layout and the exact KPI values the finished dashboard must show (`dashboard/expected_kpis.json`). A Python-rendered layout preview is in `outputs/figures/17_dashboard_preview.png`.

## Technologies and why

| Tool | Purpose |
|---|---|
| pandas, NumPy | cleaning, feature engineering, aggregation |
| Matplotlib, Seaborn | EDA and model visuals |
| scikit-learn | leakage-safe pipelines, three models, cross-validated tuning, calibration, permutation importance |
| PostgreSQL | normalised storage and business queries |
| Jupyter | reproducible narrative |
| Power BI | interactive dashboard |

## Method highlights (good interview talking points)

* **Leakage control:** split before fitting; scaling/encoding inside a `Pipeline`; tuning only on training folds; model chosen by training-CV score so the test set stays untouched; identifiers and the target excluded.
* **Imbalance:** `class_weight`; evaluation by recall, precision, F1, ROC-AUC, PR-AUC and confusion matrices, never accuracy alone (the do-nothing baseline already scores 73.5%).
* **Calibrated, out-of-fold risk scores**, so tier probabilities are trustworthy and no customer is scored by a model that saw their label. Tier cut-offs (0.25 / 0.50) are fixed and explainable, and verified against observed churn on both out-of-fold and held-out data.
* **Confounding awareness:** contract, tenure and payment overlap, so key effects were re-tested inside the month-to-month segment.
* **Validation:** assertion checks in cleaning; SQL answers asserted equal to independent pandas results; the pipeline reproduces identical scores run to run.

## Limitations

Association, not causation; one undated snapshot (no out-of-time validation); no complaint, usage, network or competitor data; modest sample (374 test churners); precision around 0.53 at the 0.5 threshold; revenue at risk is an expected value, not a forecast. Details in Section 11 of the final report.

## Data credit

Telco Customer Churn sample dataset, originally published by IBM and distributed on Kaggle. Used here for educational and portfolio purposes.
