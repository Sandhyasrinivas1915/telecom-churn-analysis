# Power BI Build Guide - Telecom Churn Dashboard

Power BI Desktop files (`.pbix`) cannot be generated outside Power BI Desktop (Windows), so this package gives you everything
needed to build the dashboard in about 45-60 minutes, plus the exact numbers to verify it against.

**Preview of the target layout:** `outputs/figures/17_dashboard_preview.png` (drawn in Python from the same data).

## 1. Files in this package
| File | Purpose |
|---|---|
| `data/customer_dashboard_data.csv` | One row per customer (7,043 rows): attributes, churn outcome, churn probability, risk tier, revenue at risk, sort columns |
| `data/dim_risk_tier.csv`, `data/dim_tenure_group.csv` | Optional small dimension tables (tier definitions / ordering) |
| `DAX_measures.dax` | All measures |
| `telco_theme.json` | Colour theme matching the report figures |
| `expected_kpis.json` | Values your dashboard must reproduce |

## 2. Load the data
1. Power BI Desktop -> **Get data -> Text/CSV** -> `dashboard/data/customer_dashboard_data.csv` -> **Transform data**.
2. Confirm types: `MonthlyCharges`, `TotalCharges`, `ChurnProbability`, `RevenueAtRisk`, `ActiveRevenueAtRisk` = Decimal; `tenure`, flags and sort columns = Whole number; the rest = Text. Name the table **Customers**. **Close & Apply**.
3. *Alternative (live database):* Get data -> PostgreSQL database -> server `localhost`, database `telco_churn` -> select view `v_customer_360`. The measure formulas then need the column names from that view (they are snake_case), so the CSV route is easier.
4. **Sort by column** (Table view -> select column -> Column tools -> Sort by column): `TenureGroup` by `TenureGroupSort`; `RiskTier` by `RiskTierSort`; `ChargeBand` by `ChargeBandSort`.
5. **View -> Themes -> Browse for themes** -> `telco_theme.json`.
6. Paste measures from `DAX_measures.dax` (Modeling -> New measure) and set the formats noted in the comments.

## 3. Page 1 - Executive Overview (matches the preview image)
| Visual | Fields |
|---|---|
| 6 KPI **Cards** | Total Customers, Churned Customers, Retained Customers, Churn Rate %, Avg Monthly Charges, Revenue at Risk |
| **Clustered column** - Churn by contract | X: `Contract`, Y: `Churn Rate %` |
| **Clustered column** - Churn by tenure group | X: `TenureGroup`, Y: `Churn Rate %` |
| **Clustered column** - Churn by payment method | X: `PaymentMethod`, Y: `Churn Rate %` (sort descending) |
| **Column** - Risk distribution | X: `RiskTier`, Y: `Total Customers`; colour: Low green, Medium amber, High red |
| **Column** - Revenue at risk | X: `RiskTier`, Y: `Revenue at Risk` |
| **Clustered column** - Churn by internet service | X: `InternetService`, Y: `Churn Rate %` |
| **Slicers** (left or top, "Tile" style) | `Contract`, `InternetService`, `PaymentMethod`, `TenureGroup`, `SeniorLabel`, `RiskTier`, `Dependents` |

Tips: show data labels; add a constant line at 26.54% on the churn-rate charts (Analytics pane); set the page background to `#F4F6F8` and give visuals a white background with rounded corners.

## 4. Page 2 - Churn Drivers
* **Matrix** (heat-map): rows `Contract`, columns `InternetService`, values `Churn Rate %`, conditional-format background (white -> red). Expected: month-to-month + fiber optic = 54.6%.
* **Clustered bar**: `TechSupport` and `OnlineSecurity` (two visuals) by `Churn Rate %`, filtered to `InternetService <> No`. Expected: about 15% with vs about 42% without.
* **Column**: `NumAddOnServices` by `Churn Rate %` (internet customers only).
* **Scatter / histogram**: `tenure` vs churn, or `ChargeBand` by `Churn Rate %`.
* **Decomposition tree** (Analyze = `Churned Customers`, Explain by = `Contract`, `InternetService`, `PaymentMethod`, `TenureGroup`, `TechSupport`) lets viewers explore the drivers interactively.

## 5. Page 3 - Retention Action List
* Slicers: `RiskTier` (preselect **High**), `Contract`, `PaymentMethod`; page-level filter `ChurnFlag = 0` (active customers only).
* **Table**: `customerID`, `Contract`, `InternetService`, `PaymentMethod`, `tenure`, `MonthlyCharges`, `ChurnProbability`, `ActiveRevenueAtRisk`; sort by `ActiveRevenueAtRisk` descending; data bars on `ActiveRevenueAtRisk`.
* Cards: Active High-Risk Customers, Active High-Risk Monthly Revenue.
* Add **Drillthrough** (customerID) or a tooltip page if you want a customer-detail view.

## 6. Verify before sharing (all values come from the real data)
With **no slicers applied**, your cards must show:

| KPI | Expected |
|---|---|
| Total Customers | 7,043 |
| Churned Customers | 1,869 |
| Retained Customers | 5,174 |
| Churn Rate % | 26.54% |
| Avg Monthly Charges | $64.76 |
| Monthly Revenue Lost | $139,130.85 |
| Revenue at Risk (active, expected) | $67,467.03 |
| Active High-Risk Customers | 588 (monthly revenue $44,920.30) |
| Customers by tier (Low / Medium / High) | 4,170 / 1,226 / 1,647 |

Spot checks: churn by contract = 42.71% / 11.27% / 2.83%; electronic check = 45.29%; fiber optic = 41.89%.

## 7. Definitions to put in a tooltip or footnote
* **Churn rate** = churned customers / customers in the slice.
* **Risk tier** = out-of-fold calibrated churn probability: Low < 0.25, Medium 0.25-0.50, High >= 0.50.
* **Revenue at Risk** = sum of (churn probability x monthly charge) over customers who have not churned yet. It is an *expected* value, not a forecast of a specific loss.

## 8. Publishing
Save as `dashboard/Telco_Churn_Dashboard.pbix`, export a PDF/PNG of each page for the portfolio, and optionally publish to Power BI Service (free account) to get a shareable link. Add a screenshot to the README.
