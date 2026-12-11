"""Stage 3 - Exploratory Data Analysis.

Each analyse_* function computes a table from the cleaned data, saves a labelled figure to
outputs/figures/ and the table to outputs/tables/, and returns the table.

Run all:  python src/eda.py
"""
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats

from config import (CLEAN_PATH, FIG_DIR, TABLE_DIR, PALETTE, C_CHURNED, C_RETAINED)

sns.set_theme(style="whitegrid", context="notebook")
plt.rcParams.update({"figure.dpi": 110, "axes.titleweight": "bold", "axes.titlesize": 13})
FIG_DIR.mkdir(parents=True, exist_ok=True)
TABLE_DIR.mkdir(parents=True, exist_ok=True)


def load() -> pd.DataFrame:
    df = pd.read_csv(CLEAN_PATH)
    df["TenureGroup"] = pd.Categorical(df["TenureGroup"],
        ["0-12 months", "13-24 months", "25-48 months", "49-72 months"], ordered=True)
    return df


def churn_rate_table(df, col, order=None):
    """Customers, churners and churn % per category (churn rate = churners / customers)."""
    t = (df.groupby(col, observed=True)["ChurnFlag"].agg(customers="count", churned="sum")
           .assign(churn_rate_pct=lambda x: (x.churned / x.customers * 100).round(2)))
    if order is not None:
        t = t.loc[order]
    return t


def _save(fig, name):
    fig.tight_layout()
    fig.savefig(FIG_DIR / name, bbox_inches="tight")
    plt.close(fig)


def _rate_bar(ax, t, title, xlabel, overall, rotate=0):
    """Bar chart of churn rate with value labels and an overall-average reference line."""
    bars = ax.bar(t.index.astype(str), t.churn_rate_pct, color=C_CHURNED, alpha=.9)
    ax.axhline(overall, color="grey", ls="--", lw=1.2, label=f"Overall churn {overall:.1f}%")
    for b, (n, r) in zip(bars, zip(t.customers, t.churn_rate_pct)):
        ax.text(b.get_x() + b.get_width() / 2, r + .6, f"{r:.1f}%\n(n={n:,})", ha="center", va="bottom", fontsize=9)
    ax.set_title(title); ax.set_xlabel(xlabel); ax.set_ylabel("Churn rate (%)")
    ax.set_ylim(0, t.churn_rate_pct.max() * 1.25); ax.legend(loc="upper right")
    plt.setp(ax.get_xticklabels(), rotation=rotate, ha="right" if rotate else "center")


# 1 ---------------------------------------------------------------- overall churn
def analyse_overall(df):
    t = df.Churn.value_counts().rename_axis("Churn").to_frame("customers")
    t["pct"] = (t.customers / t.customers.sum() * 100).round(2)
    fig, ax = plt.subplots(figsize=(5.5, 5))
    ax.pie(t.customers, labels=[f"{i}\n{c:,} ({p:.1f}%)" for i, c, p in zip(t.index, t.customers, t.pct)],
           colors=[PALETTE[i] for i in t.index], startangle=90, wedgeprops=dict(width=.42, edgecolor="white"))
    ax.set_title("Overall Customer Churn")
    _save(fig, "01_overall_churn.png"); t.to_csv(TABLE_DIR / "01_overall_churn.csv"); return t


# 2 ---------------------------------------------------------------- contract
def analyse_contract(df):
    order = ["Month-to-month", "One year", "Two year"]
    t = churn_rate_table(df, "Contract", order)
    fig, ax = plt.subplots(figsize=(7, 5))
    _rate_bar(ax, t, "Churn Rate by Contract Type", "Contract type", df.ChurnFlag.mean() * 100)
    _save(fig, "02_churn_by_contract.png"); t.to_csv(TABLE_DIR / "02_churn_by_contract.csv"); return t


# 3 ---------------------------------------------------------------- tenure
def analyse_tenure(df):
    t = churn_rate_table(df, "TenureGroup")
    # month-by-month churn rate (survival-style view); bins of 6 months for stability
    df = df.assign(T6=pd.cut(df.tenure, bins=range(-1, 79, 6)))
    fine = df.groupby("T6", observed=True).ChurnFlag.mean().mul(100)
    fine.index = [("72" if int(i.left) + 1 == 72 else f"{int(i.left)+1}-{int(i.right)}") for i in fine.index]
    fig, axes = plt.subplots(1, 3, figsize=(17, 4.8))
    for lab, col in [("No", C_RETAINED), ("Yes", C_CHURNED)]:
        axes[0].hist(df.loc[df.Churn == lab, "tenure"], bins=36, alpha=.65, color=col,
                     label="Churned" if lab == "Yes" else "Retained")
    axes[0].set_title("Tenure Distribution by Churn Status"); axes[0].set_xlabel("Tenure (months)")
    axes[0].set_ylabel("Customers"); axes[0].legend()
    _rate_bar(axes[1], t, "Churn Rate by Tenure Group", "Tenure group", df.ChurnFlag.mean() * 100)
    axes[2].plot(fine.index, fine.values, marker="o", color=C_CHURNED)
    axes[2].set_title("Churn Rate by Tenure (6-month bands)"); axes[2].set_xlabel("Tenure band (months)")
    axes[2].set_ylabel("Churn rate (%)"); plt.setp(axes[2].get_xticklabels(), rotation=45, ha="right")
    _save(fig, "03_churn_by_tenure.png")
    t.to_csv(TABLE_DIR / "03_churn_by_tenure_group.csv"); fine.rename("churn_rate_pct").to_csv(TABLE_DIR / "03_churn_by_tenure_band.csv")
    return t, fine


# 4 ---------------------------------------------------------------- monthly charges
def analyse_monthly_charges(df):
    df = df.assign(ChargeBand=pd.cut(df.MonthlyCharges, bins=[0, 35, 55, 75, 95, 200],
        labels=["<=$35", "$35-55", "$55-75", "$75-95", ">$95"]))
    t = churn_rate_table(df, "ChargeBand")
    summ = df.groupby("Churn").MonthlyCharges.agg(["mean", "median"]).round(2)
    fig, axes = plt.subplots(1, 3, figsize=(17, 4.8))
    sns.kdeplot(data=df, x="MonthlyCharges", hue="Churn", palette=PALETTE, fill=True, common_norm=False, ax=axes[0])
    axes[0].set_title("Monthly Charges Density by Churn"); axes[0].set_xlabel("Monthly charges ($)")
    sns.boxplot(data=df, x="Churn", y="MonthlyCharges", palette=PALETTE, hue="Churn", legend=False, order=["No", "Yes"], ax=axes[1])
    axes[1].set_title("Monthly Charges: Retained vs Churned"); axes[1].set_xticks([0, 1], ["Retained", "Churned"])
    axes[1].set_ylabel("Monthly charges ($)")
    _rate_bar(axes[2], t, "Churn Rate by Monthly Charge Band", "Monthly charge band", df.ChurnFlag.mean() * 100)
    _save(fig, "04_churn_by_monthly_charges.png")
    t.to_csv(TABLE_DIR / "04_churn_by_charge_band.csv"); summ.to_csv(TABLE_DIR / "04_monthly_charges_summary.csv")
    return t, summ


# 5 ---------------------------------------------------------------- payment method
def analyse_payment(df):
    t = churn_rate_table(df, "PaymentMethod").sort_values("churn_rate_pct", ascending=False)
    fig, ax = plt.subplots(figsize=(9, 5.2))
    _rate_bar(ax, t, "Churn Rate by Payment Method", "Payment method", df.ChurnFlag.mean() * 100, rotate=20)
    _save(fig, "05_churn_by_payment.png"); t.to_csv(TABLE_DIR / "05_churn_by_payment.csv"); return t


# 6 ---------------------------------------------------------------- internet service
def analyse_internet(df):
    t = churn_rate_table(df, "InternetService", ["DSL", "Fiber optic", "No"])
    fig, ax = plt.subplots(figsize=(7, 5))
    _rate_bar(ax, t, "Churn Rate by Internet Service", "Internet service", df.ChurnFlag.mean() * 100)
    _save(fig, "06_churn_by_internet.png"); t.to_csv(TABLE_DIR / "06_churn_by_internet.csv")
    # companion: fiber vs DSL mean price (is it price or technology?)
    price = df.groupby("InternetService").MonthlyCharges.mean().round(2)
    price.to_csv(TABLE_DIR / "06_avg_charge_by_internet.csv")
    return t, price


# 7 ---------------------------------------------------------------- senior citizen
def analyse_senior(df):
    t = churn_rate_table(df, "SeniorCitizen", ["No", "Yes"])
    t.index = ["Non-senior", "Senior"]
    fig, ax = plt.subplots(figsize=(6, 5))
    _rate_bar(ax, t, "Churn Rate by Senior Citizen Status", "Customer group", df.ChurnFlag.mean() * 100)
    _save(fig, "07_churn_by_senior.png"); t.to_csv(TABLE_DIR / "07_churn_by_senior.csv"); return t


# 8 ---------------------------------------------------------------- dependents / partner
def analyse_household(df):
    dep = churn_rate_table(df, "Dependents", ["No", "Yes"])
    par = churn_rate_table(df, "Partner", ["No", "Yes"])
    df = df.assign(Household=np.select(
        [(df.Partner == "No") & (df.Dependents == "No"), (df.Partner == "Yes") & (df.Dependents == "No"),
         (df.Partner == "No") & (df.Dependents == "Yes")], ["Single, no dependents", "Partner only", "Dependents only"],
        default="Partner + dependents"))
    hh = churn_rate_table(df, "Household").sort_values("churn_rate_pct", ascending=False)
    fig, axes = plt.subplots(1, 3, figsize=(17, 4.8))
    overall = df.ChurnFlag.mean() * 100
    _rate_bar(axes[0], dep, "Churn by Dependents", "Has dependents", overall)
    _rate_bar(axes[1], par, "Churn by Partner", "Has partner", overall)
    _rate_bar(axes[2], hh, "Churn by Household Type", "Household type", overall, rotate=20)
    _save(fig, "08_churn_by_household.png")
    for n, x in [("dependents", dep), ("partner", par), ("household", hh)]:
        x.to_csv(TABLE_DIR / f"08_churn_by_{n}.csv")
    return dep, par, hh


# 9 ---------------------------------------------------------------- service combinations
def analyse_services(df):
    # (a) contract x internet heatmap
    pivot = df.pivot_table(index="Contract", columns="InternetService", values="ChurnFlag", aggfunc="mean").mul(100).round(1)
    pivot = pivot.loc[["Month-to-month", "One year", "Two year"], ["DSL", "Fiber optic", "No"]]
    # (b) protective add-ons (internet customers only)
    inet = df[df.InternetService != "No"]
    addon_rows = []
    for c in ["OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport", "StreamingTV", "StreamingMovies"]:
        for v in ["Yes", "No"]:
            s = inet[inet[c] == v]
            addon_rows.append({"service": c, "has_service": v, "customers": len(s), "churn_rate_pct": round(s.ChurnFlag.mean() * 100, 2)})
    addons = pd.DataFrame(addon_rows)
    # (c) number of add-ons
    nadd = churn_rate_table(inet, "NumAddOnServices")
    # (d) phone service / multiple lines
    phone = churn_rate_table(df.assign(PhoneProfile=np.select(
        [df.PhoneService == "No", df.MultipleLines == "Yes"], ["No phone", "Multiple lines"], "Single line")), "PhoneProfile")
    # (e) tenure x contract
    tc = df.pivot_table(index="TenureGroup", columns="Contract", values="ChurnFlag", aggfunc="mean", observed=True).mul(100).round(1)
    tc = tc[["Month-to-month", "One year", "Two year"]]
    # (f) fiber + no tech support + month-to-month
    risky = df[(df.Contract == "Month-to-month") & (df.InternetService == "Fiber optic") & (df.TechSupport == "No")]
    risky_stats = {"customers": int(len(risky)), "pct_of_base": round(len(risky) / len(df) * 100, 2),
                   "churn_rate_pct": round(risky.ChurnFlag.mean() * 100, 2)}

    fig, axes = plt.subplots(2, 2, figsize=(15, 11))
    sns.heatmap(pivot, annot=True, fmt=".1f", cmap="Reds", cbar_kws={"label": "Churn rate (%)"}, ax=axes[0, 0])
    axes[0, 0].set_title("Churn Rate (%): Contract x Internet Service"); axes[0, 0].set_xlabel(""); axes[0, 0].set_ylabel("")
    sns.heatmap(tc, annot=True, fmt=".1f", cmap="Reds", cbar_kws={"label": "Churn rate (%)"}, ax=axes[0, 1])
    axes[0, 1].set_title("Churn Rate (%): Tenure Group x Contract"); axes[0, 1].set_xlabel(""); axes[0, 1].set_ylabel("")
    p = addons.pivot(index="service", columns="has_service", values="churn_rate_pct")[["Yes", "No"]]
    p.plot.barh(ax=axes[1, 0], color=[C_RETAINED, C_CHURNED])
    axes[1, 0].set_title("Churn Rate by Add-on Service (internet customers)"); axes[1, 0].set_xlabel("Churn rate (%)")
    axes[1, 0].legend(title="Has service", loc="lower right"); axes[1, 0].set_ylabel("")
    axes[1, 1].bar(nadd.index.astype(str), nadd.churn_rate_pct, color=C_CHURNED)
    for i, (r, n) in enumerate(zip(nadd.churn_rate_pct, nadd.customers)):
        axes[1, 1].text(i, r + .5, f"{r:.1f}%\n(n={n})", ha="center", fontsize=8)
    axes[1, 1].set_title("Churn Rate by Number of Add-ons (internet customers)")
    axes[1, 1].set_xlabel("Number of add-on services (0-6)"); axes[1, 1].set_ylabel("Churn rate (%)")
    axes[1, 1].set_ylim(0, nadd.churn_rate_pct.max() * 1.25)
    _save(fig, "09_service_combinations.png")
    pivot.to_csv(TABLE_DIR / "09_contract_x_internet.csv"); tc.to_csv(TABLE_DIR / "09_tenure_x_contract.csv")
    addons.to_csv(TABLE_DIR / "09_addons.csv", index=False); nadd.to_csv(TABLE_DIR / "09_num_addons.csv")
    phone.to_csv(TABLE_DIR / "09_phone_profile.csv")
    return dict(pivot=pivot, tenure_contract=tc, addons=addons, num_addons=nadd, phone=phone, risky=risky_stats)


# factor strength ------------------------------------------------------------
def cramers_v(x, y):
    ct = pd.crosstab(x, y); chi2 = stats.chi2_contingency(ct)[0]
    n = ct.values.sum(); r, k = ct.shape
    return np.sqrt((chi2 / n) / (min(r, k) - 1))


def factor_strength(df):
    """Association of each feature with churn: Cramer's V (categorical) or point-biserial r (numeric).
    Association only - not causal, and not a substitute for model-based importance."""
    rows = []
    for c in ["Contract", "TenureGroup", "InternetService", "PaymentMethod", "OnlineSecurity", "TechSupport",
              "OnlineBackup", "DeviceProtection", "PaperlessBilling", "SeniorCitizen", "Dependents", "Partner",
              "StreamingTV", "StreamingMovies", "MultipleLines", "PhoneService", "gender"]:
        ct = pd.crosstab(df[c], df.ChurnFlag)
        rows.append({"feature": c, "type": "categorical", "strength": round(cramers_v(df[c], df.ChurnFlag), 3),
                     "chi2_p_value": stats.chi2_contingency(ct)[1]})
    for c in ["tenure", "MonthlyCharges", "TotalCharges", "NumAddOnServices"]:
        r, p = stats.pointbiserialr(df.ChurnFlag, df[c])
        rows.append({"feature": c, "type": "numeric", "strength": round(abs(r), 3), "chi2_p_value": p})
    t = pd.DataFrame(rows).sort_values("strength", ascending=False).reset_index(drop=True)
    t["significant_at_0.05"] = t.chi2_p_value < 0.05
    fig, ax = plt.subplots(figsize=(9, 7))
    colors = [C_CHURNED if s else "#B0B0B0" for s in t["significant_at_0.05"]]
    ax.barh(t.feature[::-1], t.strength[::-1], color=colors[::-1])
    ax.set_title("Strength of Association with Churn"); ax.set_xlabel("Cramer's V (categorical) / |point-biserial r| (numeric)")
    for i, v in enumerate(t.strength[::-1]): ax.text(v + .004, i, f"{v:.2f}", va="center", fontsize=8)
    _save(fig, "10_factor_strength.png"); t.to_csv(TABLE_DIR / "10_factor_strength.csv", index=False)
    return t


def correlation_heatmap(df):
    num = df[["tenure", "MonthlyCharges", "TotalCharges", "NumAddOnServices", "ChurnFlag"]].corr().round(2)
    fig, ax = plt.subplots(figsize=(6.5, 5.5))
    sns.heatmap(num, annot=True, cmap="coolwarm", center=0, ax=ax); ax.set_title("Correlation Matrix (numeric features)")
    _save(fig, "11_correlation_matrix.png"); num.to_csv(TABLE_DIR / "11_correlation_matrix.csv"); return num


def confounding_checks(df):
    """Contract, tenure and payment method are correlated, so re-check key drivers *within* the
    month-to-month segment (where most churn happens) to see which patterns are not just a contract effect."""
    m = df[df.Contract == "Month-to-month"]
    rows = []
    for col, vals in [("PaymentMethod", None), ("InternetService", None), ("SeniorCitizen", None),
                      ("TechSupport", None), ("OnlineSecurity", None), ("Dependents", None), ("PaperlessBilling", None)]:
        g = m.groupby(col).ChurnFlag.agg(["count", "mean"])
        for k, r in g.iterrows():
            rows.append({"segment": "Month-to-month only", "feature": col, "value": k,
                         "customers": int(r["count"]), "churn_rate_pct": round(r["mean"] * 100, 2)})
    t = pd.DataFrame(rows)
    t.to_csv(TABLE_DIR / "12_confounding_month_to_month.csv", index=False)
    long_short = df[df.Contract != "Month-to-month"].groupby("PaymentMethod").ChurnFlag.agg(["count", "mean"]).round(4)
    long_short.to_csv(TABLE_DIR / "12_payment_among_contract_customers.csv")
    cells = (df[(df.Contract == "Two year") & (df.tenure <= 24)].ChurnFlag.agg(["count", "sum"]))
    return t, long_short, cells


def run_all():
    df = load()
    res = {"overall": analyse_overall(df), "contract": analyse_contract(df), "tenure": analyse_tenure(df),
           "charges": analyse_monthly_charges(df), "payment": analyse_payment(df), "internet": analyse_internet(df),
           "senior": analyse_senior(df), "household": analyse_household(df), "services": analyse_services(df),
           "strength": factor_strength(df), "corr": correlation_heatmap(df),
           "confounding": confounding_checks(df)}
    return df, res


if __name__ == "__main__":
    pd.set_option("display.width", 200)
    df, res = run_all()
    for k, v in res.items():
        print(f"\n===== {k} =====")
        if isinstance(v, dict):
            for kk, vv in v.items(): print(f"--- {kk}\n{vv}")
        elif isinstance(v, tuple):
            for vv in v: print(vv, "\n")
        else:
            print(v)
    print("\nFigures:", sorted(p.name for p in FIG_DIR.glob("*.png")))
