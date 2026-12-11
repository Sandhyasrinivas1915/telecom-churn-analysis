"""Central paths and constants so every script/notebook uses the same locations."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = ROOT / "data" / "raw" / "Telco-Customer-Churn.csv"
CLEAN_PATH = ROOT / "data" / "processed" / "telco_clean.csv"
OUT_DIR = ROOT / "outputs"
FIG_DIR = OUT_DIR / "figures"
TABLE_DIR = OUT_DIR / "tables"
REPORT_DIR = OUT_DIR / "reports"
SCORED_DIR = OUT_DIR / "scored"
MODEL_DIR = ROOT / "models"
RANDOM_STATE = 42

# Consistent palette used in every chart
C_RETAINED = "#2E86AB"
C_CHURNED = "#E4572E"
PALETTE = {"No": C_RETAINED, "Yes": C_CHURNED}
