"""Stage 6 - Prepare Power BI data, expected KPI values and a Python-rendered layout preview.

Run:  python src/prepare_dashboard_data.py
Outputs: dashboard/data/*.csv, dashboard/expected_kpis.json, outputs/figures/17_dashboard_preview.png
"""
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from config import ROOT, CLEAN_PATH, SCORED_DIR, FIG_DIR, C_CHURNED, C_RETAINED

OUT = ROOT / "dashboard" / "data"
OUT.mkdir(parents=True, exist_ok=True)
TENURE_ORDER = ["0-12 months", "13-24 months", "25-48 months", "49-72 months"]
BAND_LABELS = ["<= $35", "$35-55", "$55-75", "$75-95", "> $95"]
TIERS = ["Low", "Medium", "High"]


def build():
    clean = pd.read_csv(CLEAN_PATH)
    sc = pd.read_csv(SCORED_DIR / "customer_risk_scores.csv")[["customerID", "churn_probability", "risk_tier", "revenue_at_risk"]]
    d = clean.merge(sc, on="customerID", validate="one_to_one")
    d["ChurnStatus"] = np.where(d.ChurnFlag == 1, "Churned", "Retained")
    d["SeniorLabel"] = np.where(d.SeniorCitizen == "Yes", "Senior", "Non-senior")
    d["TenureGroupSort"] = d.TenureGroup.map({g: i + 1 for i, g in enumerate(TENURE_ORDER)})
    d["ChargeBand"] = pd.cut(d.MonthlyCharges, [0, 35, 55, 75, 95, 200], labels=BAND_LABELS).astype(str)
    d["ChargeBandSort"] = pd.cut(d.MonthlyCharges, [0, 35, 55, 75, 95, 200], labels=range(1, 6)).astype(int)
    d["RiskTierSort"] = d.risk_tier.map({"Low": 1, "Medium": 2, "High": 3})
    d["ActiveFlag"] = 1 - d.ChurnFlag
    d["ActiveRevenueAtRisk"] = np.where(d.ActiveFlag == 1, d.revenue_at_risk, 0.0)  # expected monthly loss, active customers only
    d = d.rename(columns={"churn_probability": "ChurnProbability", "risk_tier": "RiskTier", "revenue_at_risk": "RevenueAtRisk"})
    cols = ["customerID", "gender", "SeniorLabel", "Partner", "Dependents", "tenure", "TenureGroup", "TenureGroupSort", "Contract",
            "InternetService", "PaymentMethod", "OnlineSecurity", "TechSupport", "PaperlessBilling", "NumAddOnServices",
            "MonthlyCharges", "TotalCharges", "ChargeBand", "ChargeBandSort", "Churn", "ChurnFlag", "ChurnStatus", "ActiveFlag",
            "ChurnProbability", "RiskTier", "RiskTierSort", "RevenueAtRisk", "ActiveRevenueAtRisk"]
    d[cols].to_csv(OUT / "customer_dashboard_data.csv", index=False)
    pd.DataFrame({"RiskTier": TIERS, "RiskTierSort": [1, 2, 3],
                  "Definition": ["Probability < 0.25", "0.25 <= Probability < 0.50", "Probability >= 0.50"]}).to_csv(OUT / "dim_risk_tier.csv", index=False)
    pd.DataFrame({"TenureGroup": TENURE_ORDER, "TenureGroupSort": [1, 2, 3, 4]}).to_csv(OUT / "dim_tenure_group.csv", index=False)
    return d


def kpis(d):
    act = d[d.ActiveFlag == 1]
    k = {"total_customers": int(len(d)), "churned_customers": int(d.ChurnFlag.sum()), "retained_customers": int(d.ActiveFlag.sum()),
         "churn_rate_pct": round(float(d.ChurnFlag.mean() * 100), 2), "avg_monthly_charges": round(float(d.MonthlyCharges.mean()), 2),
         "monthly_revenue_lost_to_churn": round(float(d.loc[d.ChurnFlag == 1, "MonthlyCharges"].sum()), 2),
         "revenue_at_risk_active_expected": round(float(act.RevenueAtRisk.sum()), 2),
         "active_high_risk_customers": int((act.RiskTier == "High").sum()),
         "active_high_risk_monthly_revenue": round(float(act.loc[act.RiskTier == "High", "MonthlyCharges"].sum()), 2),
         "customers_by_tier": d.RiskTier.value_counts().reindex(TIERS).to_dict()}
    (ROOT / "dashboard" / "expected_kpis.json").write_text(json.dumps(k, indent=2))
    return k


def preview(d, k):
    """Static preview of the intended Power BI layout, drawn with matplotlib from the same data."""
    fig = plt.figure(figsize=(19, 11), facecolor="#F4F6F8")
    fig.suptitle("Telecom Customer Churn Dashboard - layout preview (rendered in Python from the dashboard data; not the Power BI file)",
                 fontsize=13, fontweight="bold", y=0.985)
    cards = [("Total Customers", f"{k['total_customers']:,}"), ("Churned", f"{k['churned_customers']:,}"), ("Retained", f"{k['retained_customers']:,}"),
             ("Churn Rate", f"{k['churn_rate_pct']:.2f}%"), ("Avg Monthly Charges", f"${k['avg_monthly_charges']:.2f}"),
             ("Revenue at Risk (monthly)", f"${k['revenue_at_risk_active_expected']:,.0f}")]
    for i, (t, v) in enumerate(cards):
        ax = fig.add_axes([0.02 + i * 0.1635, 0.84, 0.15, 0.11]); ax.set_xticks([]); ax.set_yticks([])
        ax.set_facecolor("white"); [s.set_color("#D0D5DB") for s in ax.spines.values()]
        ax.text(.5, .66, v, ha="center", va="center", fontsize=22, fontweight="bold", color=C_CHURNED if t in ("Churned", "Churn Rate", "Revenue at Risk (monthly)") else "#1F3A5F")
        ax.text(.5, .22, t, ha="center", va="center", fontsize=10.5, color="#555")

    def rate(col, order=None):
        t = d.groupby(col).ChurnFlag.mean().mul(100)
        return t.reindex(order) if order else t.sort_values(ascending=False)

    def panel(pos, title):
        ax = fig.add_axes(pos); ax.set_facecolor("white"); ax.set_title(title, fontsize=11, fontweight="bold", loc="left")
        for s in ("top", "right"): ax.spines[s].set_visible(False)
        return ax

    def bars(ax, s, color=C_CHURNED, fmt="{:.1f}%"):
        b = ax.bar(s.index, s.values, color=color)
        for r, v in zip(b, s.values): ax.text(r.get_x() + r.get_width() / 2, v + s.max() * .02, fmt.format(v), ha="center", fontsize=9)
        ax.set_ylim(0, s.max() * 1.18)

    ax = panel([0.04, 0.47, 0.27, 0.3], "Churn Rate by Contract Type"); bars(ax, rate("Contract", ["Month-to-month", "One year", "Two year"]))
    ax = panel([0.375, 0.47, 0.27, 0.3], "Churn Rate by Tenure Group"); bars(ax, rate("TenureGroup", TENURE_ORDER)); ax.tick_params(axis="x", labelsize=8.5)
    ax = panel([0.71, 0.47, 0.27, 0.3], "Churn Rate by Payment Method"); s = rate("PaymentMethod")
    bars(ax, s); ax.set_xticks(range(len(s)), [i.replace(" (automatic)", "\n(auto)") for i in s.index], fontsize=8.5)
    ax = panel([0.04, 0.07, 0.27, 0.3], "Customers by Risk Tier"); c = d.RiskTier.value_counts().reindex(TIERS)
    bars(ax, c, color=["#4CAF50", "#F2B134", C_CHURNED], fmt="{:,.0f}")
    ax = panel([0.375, 0.07, 0.27, 0.3], "Expected Monthly Revenue at Risk by Tier (active customers)")
    r = d[d.ActiveFlag == 1].groupby("RiskTier").RevenueAtRisk.sum().reindex(TIERS)
    bars(ax, r, color=["#4CAF50", "#F2B134", C_CHURNED], fmt="${:,.0f}")
    ax = panel([0.71, 0.07, 0.27, 0.3], "Churn Rate by Internet Service"); bars(ax, rate("InternetService", ["DSL", "Fiber optic", "No"]))
    fig.text(0.02, 0.012, "Slicers in Power BI: Contract, Internet Service, Payment Method, Tenure Group, Senior Citizen, Risk Tier, Dependents. "
             "KPI cards respond to all slicers.", fontsize=9.5, color="#555")
    fig.savefig(FIG_DIR / "17_dashboard_preview.png", dpi=110, bbox_inches="tight", facecolor=fig.get_facecolor()); plt.close(fig)


if __name__ == "__main__":
    d = build(); k = kpis(d); preview(d, k)
    print(json.dumps(k, indent=2)); print("rows:", len(d), "| files:", sorted(p.name for p in OUT.glob("*.csv")))
