# Exploratory Data Analysis Report: Telecom Customer Churn

**Dataset:** Telco Customer Churn (7,043 customers, 21 raw columns; cleaned file `data/processed/telco_clean.csv`)  
**Method:** every number in this report is computed from the cleaned data by `src/eda.py`; supporting tables are in `outputs/tables/`.  
**Churn rate** = churned customers / customers in the group. The company average is **26.54%**.

## Executive summary

- Churn is concentrated: **month-to-month contracts** hold 55% of customers but **88.6%** of churners.
- Risk is front-loaded: **55.5%** of churners left within their first 12 months; churn is 47.4% in year one vs 9.5% after four years.
- **Fiber optic** (41.9%) and **electronic check** (45.3%) are the highest-risk product and payment method, and both effects persist within contract types.
- **OnlineSecurity and TechSupport** are associated with far lower churn (about 15% vs about 42%), even among month-to-month customers; streaming add-ons are not.
- The riskiest profile found is **month-to-month + fiber + no tech support**: 1,796 customers (25.5% of the base) churning at **57.5%**.
- Gender and phone service show no statistically significant relationship with churn.
- These are associations in a single snapshot, not proof of causation (see Limitations).

---

## 1. Overall Churn Rate

![1. Overall Churn Rate](../figures/01_overall_churn.png)

**What the chart represents.** Share of customers who churned versus stayed (donut chart).

**Observations**

- 1,869 of 7,043 customers churned: an overall churn rate of **26.54%**.
- 5,174 customers (73.46%) were retained.

**Analytical insight.** Roughly one in four customers left. The classes are imbalanced (about 2.8 retained customers per churner) but not extreme.

**Business interpretation.** At this rate attrition is a material revenue problem, not an edge case. For modelling, accuracy alone would be misleading: predicting 'no churn' for everyone would already score 73.5%, so recall, F1 and ROC-AUC matter.

---

## 2. Churn by Contract Type

![2. Churn by Contract Type](../figures/02_churn_by_contract.png)

**What the chart represents.** Churn rate for each contract type; the dashed line is the 26.5% company average.

**Observations**

- Month-to-month: **42.71%** churn (1,655 of 3,875 customers).
- One year: **11.27%** (166 of 1,473). Two year: **2.83%** (48 of 1,695).
- Month-to-month customers are 55% of the base but account for **88.6%** of all churners.

**Analytical insight.** Contract type is the single strongest factor associated with churn (Cramer's V = 0.41). Month-to-month churn is about 15 times the two-year rate.

**Business interpretation.** The retention problem is concentrated in one segment. Moving month-to-month customers onto 12-month or longer terms (with an incentive) is the highest-leverage lever in this data. Caveat: customers who choose long contracts may be inherently more loyal, so the effect of *offering* a contract may be smaller than the raw gap.

---

## 3. Churn by Tenure

![3. Churn by Tenure](../figures/03_churn_by_tenure.png)

**What the chart represents.** Left: tenure distribution for churned vs retained customers. Centre: churn rate by tenure group. Right: churn rate in 6-month tenure bands.

**Observations**

- Churn falls steadily with tenure: **47.44%** (0-12 months), 28.71% (13-24), 20.39% (25-48), **9.51%** (49-72).
- The first six months are the worst: 54.3% churn for tenure 0-5 months, falling to 36.5% for 6-11 months.
- Median tenure is 10 months for churned customers versus 38 months for retained ones; 55.5% of churners left within their first 12 months.
- The histogram shows a large spike of long-tenured retained customers at about 70-72 months.

**Analytical insight.** Churn is front-loaded: the risk is highest in the first year and decays as customers stay. Tenure is the second-strongest numeric factor (|r| = 0.35).

**Business interpretation.** Onboarding and the first 6-12 months deserve the most retention investment (welcome calls, early-life check-ins, first-bill explanation, early offers). Customers who pass about two years become progressively safer, so loyalty rewards there protect value rather than rescue it.

---

## 4. Churn by Monthly Charges

![4. Churn by Monthly Charges](../figures/04_churn_by_monthly_charges.png)

**What the chart represents.** Left: density of monthly charges for retained vs churned customers. Centre: box plot of the same. Right: churn rate by monthly-charge band.

**Observations**

- Churned customers pay more on average: mean **$74.44** vs $61.27 (median $79.65 vs $64.43).
- Churn is lowest in the cheapest band (<= $35: 10.89%) and highest at $75-95 (36.33%); the > $95 band is 32.28%.
- The relationship is not monotonic: the $35-55 and $55-75 bands (27.98%, 26.96%) are similar to each other.
- Within fiber-optic customers, churners actually pay *less* on average ($88.13) than retained fiber customers ($93.93).

**Analytical insight.** Higher bills are associated with churn, but price is not a clean driver on its own. The low-churn cheap band is 88% customers without internet (7.4% churn), and 86% of customers paying over $75 are on fiber, so price is entangled with service type.

**Business interpretation.** A blanket price cut is unlikely to be the best use of budget. A better test is targeted value-for-money actions for high-bill, month-to-month fiber customers (bundled security/support, price-lock offers) and monitoring bill-shock at the start of the relationship.

---

## 5. Churn by Payment Method

![5. Churn by Payment Method](../figures/05_churn_by_payment.png)

**What the chart represents.** Churn rate for each payment method, sorted from highest to lowest.

**Observations**

- Electronic check: **45.29%** churn (1,071 of 2,365), far above the others.
- Mailed check 19.11%, bank transfer (automatic) 16.71%, credit card (automatic) 15.24%.
- Electronic-check users are 33.6% of customers but **57.3%** of churners.
- The gap persists after controlling for contract: among month-to-month customers, electronic check churns at 53.73% vs 31.58-34.13% for the other methods; among one/two-year customers, 14.95% vs 3.62-5.97%.

**Analytical insight.** Payment method is the fourth-strongest factor (Cramer's V = 0.30) and the effect is not just a contract artefact. Automatic payment methods go with the lowest churn.

**Business interpretation.** Electronic-check customers are a high-risk flag in their own right. Migrating them to automatic payment (bank debit or card autopay, with a small bill credit) is a concrete, low-cost action. Whether autopay *causes* retention or simply marks more committed customers needs an A/B test.

---

## 6. Churn by Internet Service

![6. Churn by Internet Service](../figures/06_churn_by_internet.png)

**What the chart represents.** Churn rate for DSL, fiber-optic and no-internet customers.

**Observations**

- Fiber optic: **41.89%** churn (1,297 of 3,096) vs DSL 18.96% and no internet 7.40%.
- Fiber customers pay about $91.50/month on average vs $58.10 for DSL.
- Fiber customers are 44% of the base but **69.4%** of churners.
- Fiber's disadvantage holds within contract types: month-to-month fiber churns at 54.61% vs 32.22% for month-to-month DSL.

**Analytical insight.** Fiber optic is the highest-risk product and the highest-revenue one. The gap is large even within the same contract type, which suggests an issue with the fiber offer itself (price/value, service quality or competition) rather than only a customer-mix effect. The dataset cannot say which.

**Business interpretation.** Fiber is where churn costs the most. Priorities: investigate fiber service quality and competitor pricing, bundle fiber with security and tech support, and push fiber customers toward longer terms.

---

## 7. Churn by Senior Citizen Status

![7. Churn by Senior Citizen Status](../figures/07_churn_by_senior.png)

**What the chart represents.** Churn rate for senior vs non-senior customers.

**Observations**

- Senior citizens churn at **41.68%** (476 of 1,142) vs 23.61% for non-seniors.
- Seniors are only 16.2% of customers.
- The gap remains within month-to-month customers: 54.65% for seniors vs 39.57% for non-seniors.

**Analytical insight.** Seniors are materially more likely to churn, and not only because of contract mix. The group is small, so the absolute number of churners is limited (476 of 1,869).

**Business interpretation.** Consider a tailored senior offer: simpler plans, assisted support channels, and proactive outreach. Because this is a demographic attribute, use it to design service improvements and not to discriminate on price or access.

---

## 8. Churn by Dependents and Partner Status

![8. Churn by Dependents and Partner Status](../figures/08_churn_by_household.png)

**What the chart represents.** Churn rate by dependents (left), partner (centre) and the four combined household types (right).

**Observations**

- Customers without dependents churn at 31.28% vs 15.45% with dependents.
- Customers without a partner churn at 32.96% vs 19.66% with a partner.
- Combined: single with no dependents 34.24% (3,280 customers); partner only 25.41%; dependents only 21.33% (only 361 customers); partner + dependents **14.24%**.

**Analytical insight.** Household stability goes with retention: the more 'anchored' the household, the lower the churn. Dependents show the larger effect. Partner and dependents are correlated with age, tenure and contract, so part of this is not independent.

**Business interpretation.** Family-oriented bundles (multi-line or household plans) could both add value and raise switching costs for the single-person segment, which is the largest and highest-churn household type.

---

## 9. Churn by Service Combinations

![9. Churn by Service Combinations](../figures/09_service_combinations.png)

**What the chart represents.** Top-left: contract x internet service. Top-right: tenure group x contract. Bottom-left: churn rate with vs without each add-on (internet customers only). Bottom-right: churn rate by number of add-on services.

**Observations**

- Worst combination: month-to-month + fiber optic at **54.6%** churn; best: two-year + no internet (0.8%).
- Month-to-month churn declines with tenure (51.4% at 0-12 months to 26.0% at 49-72), but is still far above one-year (about 8-13%) and two-year contracts at every tenure level.
- OnlineSecurity: 14.61% churn with vs 41.77% without. TechSupport: 15.17% with vs 41.64% without. Backup and device protection show smaller gaps (21.5 vs 39.9; 22.5 vs 39.1). Streaming TV/movies show almost none (about 30% vs 33.5%).
- Churn falls steadily with the number of add-ons: 52.24% (none) to 5.28% (all six).
- Within month-to-month internet customers the protective pattern persists: TechSupport 30.70% vs 50.37%; OnlineSecurity 29.58% vs 51.05%.
- The 'highest-risk profile' (month-to-month + fiber + no tech support) covers 1,796 customers (25.5% of the base) with a **57.52%** churn rate.
- Phone service has little relationship with churn (no phone 24.93%, single line 25.04%, multiple lines 28.61%).
- No two-year customers with tenure of 24 months or less churned (0 of 158), which looks like a contractual effect.

**Analytical insight.** Risk compounds: contract, product and support add-ons combine multiplicatively. Security and support add-ons are strongly associated with lower churn even within the riskiest contract segment, whereas entertainment add-ons are not.

**Business interpretation.** Bundle or trial OnlineSecurity and TechSupport for month-to-month fiber customers (about a quarter of the base). Caveat: add-on adopters may already be more engaged, so run a controlled trial before assuming the full gap is achievable.

---

## 10. Strongest Factors Associated with Churn

![10. Strongest Factors Associated with Churn](../figures/10_factor_strength.png)

**What the chart represents.** Association strength of every feature with churn: Cramer's V for categorical features and absolute point-biserial correlation for numeric ones. Grey bars are not statistically significant at the 5% level.

| Rank | Factor | Association strength |
|---|---|---|
| 1 | Contract | 0.41 |
| 2 | tenure / TenureGroup | 0.35 |
| 3 | InternetService | 0.32 |
| 4 | PaymentMethod | 0.30 |
| 5 | TotalCharges | 0.20 |
| 6 | MonthlyCharges | 0.19 |
| 7 | PaperlessBilling | 0.19 |
| 8 | OnlineSecurity | 0.17 |
| 9 | Dependents / TechSupport | 0.16 |
| 10 | Partner / SeniorCitizen | 0.15 |

**Observations**

- The top four factors (contract, tenure, internet service, payment method) are clearly separated from the rest.
- **Gender** (V = 0.008, p = 0.49) and **PhoneService** (V = 0.011, p = 0.34) show no statistically significant association with churn.
- `TotalCharges` is largely tenure x monthly charges (correlation with tenure 0.83), so it adds little independent information and is a collinearity risk for linear models.
- These are associations, not causal effects, and several factors overlap (for example month-to-month contracts, short tenure and electronic check).

![Correlation matrix](../figures/11_correlation_matrix.png)

**Correlation matrix.** Tenure and TotalCharges are strongly correlated (0.83); MonthlyCharges and NumAddOnServices are correlated at 0.72. Tenure has the strongest negative correlation with churn (-0.35).

---

## Limitations of this analysis

- **Association, not causation.** Contract, tenure, payment method and add-ons are intertwined; the within-segment checks reduce but do not remove confounding.
- **Single snapshot.** The data does not include a calendar date or observation window, so churn *timing* and seasonality cannot be studied.
- **No complaint or ticket data.** The nearest service indicator is `TechSupport` (a subscribed add-on, not a measure of support contacts or satisfaction).
- **No competitor, network-quality or satisfaction variables**, which likely explain part of the fiber effect.
- **Small cells** (for example dependents-only households, n = 361; two-year contracts with tenure of 24 months or less, n = 158) should be read cautiously.

## Data-cleaning notes relevant to interpretation

- 11 blank `TotalCharges` values (all tenure = 0) were set to 0; "No internet service" / "No phone service" were merged into "No".
- No duplicates and no IQR outliers were found, so no customers were removed.
