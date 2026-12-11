"""Stage 2 - Data cleaning and validation for the Telco Customer Churn dataset.

Run:  python src/data_cleaning.py
Input : data/raw/Telco-Customer-Churn.csv
Output: data/processed/telco_clean.csv
"""
import numpy as np
import pandas as pd
from config import RAW_PATH, CLEAN_PATH

# Add-on services whose "No internet service" value is redundant with InternetService == "No"
INTERNET_ADDONS = ["OnlineSecurity", "OnlineBackup", "DeviceProtection",
                   "TechSupport", "StreamingTV", "StreamingMovies"]


def load_raw(path=RAW_PATH) -> pd.DataFrame:
    return pd.read_csv(path)


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    log = {"rows_in": len(df)}

    # 1. Strip whitespace in text columns (blank strings hide as "non-null")
    for c in df.select_dtypes(include=["object", "string"]).columns:
        df[c] = df[c].str.strip()

    # 2. Duplicates: exact rows and repeated customer IDs (a customer must appear once)
    log["duplicate_rows_removed"] = int(df.duplicated().sum())
    df = df.drop_duplicates()
    log["duplicate_ids_removed"] = int(df.customerID.duplicated().sum())
    df = df.drop_duplicates(subset="customerID", keep="first")

    # 3. TotalCharges is text because 11 rows are blank. All 11 have tenure == 0
    #    (customers who have not completed a first billing cycle), so TotalCharges is
    #    legitimately 0, not "unknown". Impute 0 only where tenure == 0; anything else would raise.
    df["TotalCharges"] = pd.to_numeric(df["TotalCharges"].replace("", np.nan), errors="coerce")
    missing = df["TotalCharges"].isna()
    if not (df.loc[missing, "tenure"] == 0).all():
        raise ValueError("Missing TotalCharges found for tenure > 0; needs a different treatment")
    log["totalcharges_imputed_zero"] = int(missing.sum())
    df.loc[missing, "TotalCharges"] = 0.0

    # 4. Type corrections: SeniorCitizen is a 0/1 flag stored as int; make it Yes/No like the
    #    other binary columns so encoding and charts are consistent. Target -> 0/1.
    df["SeniorCitizen"] = df["SeniorCitizen"].map({0: "No", 1: "Yes"})
    df["ChurnFlag"] = (df["Churn"] == "Yes").astype(int)

    # 5. Collapse redundant categories: "No internet service"/"No phone service" are
    #    already encoded by InternetService/PhoneService, so merge them into "No".
    #    (Keeps one clean Yes/No meaning per column and avoids redundant dummy columns.)
    for c in INTERNET_ADDONS:
        df[c] = df[c].replace("No internet service", "No")
    df["MultipleLines"] = df["MultipleLines"].replace("No phone service", "No")

    # 6. Feature preparation (derived from raw columns only; no use of the target)
    df["TenureGroup"] = pd.cut(df["tenure"], bins=[-1, 12, 24, 48, 72],
                               labels=["0-12 months", "13-24 months", "25-48 months", "49-72 months"])
    df["NumAddOnServices"] = (df[INTERNET_ADDONS] == "Yes").sum(axis=1)
    df["AvgMonthlySpend"] = np.where(df.tenure > 0, df.TotalCharges / df.tenure.replace(0, np.nan),
                                     df.MonthlyCharges)
    log["rows_out"] = len(df)
    df.attrs["log"] = log
    return df


def outlier_report(df: pd.DataFrame, cols=("tenure", "MonthlyCharges", "TotalCharges")) -> pd.DataFrame:
    """IQR rule. Reported, not removed: these are real customers, not errors."""
    rows = []
    for c in cols:
        q1, q3 = df[c].quantile([.25, .75]); iqr = q3 - q1
        lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        rows.append({"column": c, "lower_fence": round(lo, 2), "upper_fence": round(hi, 2),
                     "n_outliers": int(((df[c] < lo) | (df[c] > hi)).sum())})
    return pd.DataFrame(rows)


def validate(df: pd.DataFrame) -> None:
    """Fail loudly if the cleaned data breaks any expectation."""
    assert df.customerID.is_unique, "customerID not unique"
    assert df.isna().sum().sum() == 0, "nulls remain"
    assert set(df.Churn.unique()) == {"Yes", "No"}
    assert (df.tenure.between(0, 72)).all()
    assert (df.MonthlyCharges > 0).all() and (df.TotalCharges >= 0).all()
    assert (df.loc[df.tenure == 0, "TotalCharges"] == 0).all()
    # No phone => no multiple lines; no internet => no add-ons
    assert (df.loc[df.PhoneService == "No", "MultipleLines"] == "No").all()
    assert (df.loc[df.InternetService == "No", INTERNET_ADDONS] == "No").all().all()
    print("All validation checks passed.")


if __name__ == "__main__":
    raw = load_raw()
    out = clean(raw)
    validate(out)
    print("Cleaning log:", out.attrs["log"])
    print("\nOutlier report (IQR):\n", outlier_report(out).to_string(index=False))
    CLEAN_PATH.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(CLEAN_PATH, index=False)
    print(f"\nSaved {out.shape} -> {CLEAN_PATH}")
