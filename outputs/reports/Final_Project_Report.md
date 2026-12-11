# Telecom Customer Churn Analysis: Final Project Report

**Dataset:** Telco Customer Churn (7,043 customers, 21 attributes) | **Tools:** Python, pandas, scikit-learn, PostgreSQL, Jupyter, Power BI
**All figures in this report are computed from the data by the project's scripts; nothing is estimated or assumed.**

---

## 1. Executive summary

A quarter of this telecom's customers (**26.54%, 1,869 of 7,043**) have left, taking **$139,131 of monthly recurring revenue (30.5% of the base; about $1.67 million a year)** with them. The analysis shows that churn is concentrated, early and predictable:

* **Concentrated:** month-to-month contracts hold 55% of customers but **88.6% of churners** (42.7% churn vs 11.3% one-year and 2.8% two-year). Fiber-optic customers (41.9%) and electronic-check payers (45.3%) are the other hot spots, and both effects persist within contract types.
* **Early:** 55.5% of churners leave in their first year; churn is 47.4% in months 0-12 and only 9.5% after four years.
* **Preventable levers exist:** customers with online security or tech support churn at about 15% vs about 42% without, even among month-to-month customers (association; to be tested).
* **Predictable:** a calibrated Random Forest (test ROC-AUC 0.846, recall 0.79) sorts customers into risk tiers whose observed churn rates are **8.9% (Low), 35.8% (Medium) and 64.3% (High)**. The High tier is 23.4% of customers yet 56.7% of churners. There are **588 active High-risk customers** (all month-to-month, $44,920/month) to contact first.

Eight evidence-linked recommendations are in Section 10.

## 2. Business problem and objectives

Understand why customers leave, identify customers likely to leave next, and recommend retention actions. Specifically: quantify churn against contract type, tenure, charges, payment method, services and demographics; segment customers into Low/Medium/High risk with explainable thresholds; store the results in a relational database; and deliver a dashboard for business users.

## 3. Data

* 7,043 rows, 21 columns, one row per customer; target `Churn` (26.54% Yes), moderately imbalanced.
* No null cells and no duplicate rows or IDs. `TotalCharges` was stored as text because **11 values were blank**; all 11 customers have tenure 0 (not yet billed).
* No IQR outliers in tenure, monthly charges or total charges.
* **No complaint or ticket data exists**; `TechSupport` (a subscribed add-on) is the closest service indicator.

## 4. Methodology and architecture

```
raw CSV -> src/data_cleaning.py -> data/processed/telco_clean.csv
        -> src/eda.py          -> outputs/figures + outputs/tables
        -> src/modeling.py     -> models/churn_model.joblib + outputs/scored/customer_risk_scores.csv
        -> src/load_database.py -> PostgreSQL (5 normalised tables + view) -> sql/03_analysis_queries.sql
        -> src/prepare_dashboard_data.py -> dashboard/ (Power BI data, DAX, guide)
```

| Technology | Role |
|---|---|
| pandas / NumPy | cleaning, feature engineering, aggregation |
| Matplotlib / Seaborn | EDA and model charts |
| scikit-learn | pipelines, Logistic Regression / Decision Tree / Random Forest, cross-validation, calibration, permutation importance |
| PostgreSQL | normalised schema, business queries, a reusable `v_customer_360` view |
| Jupyter | executable narrative of the whole analysis |
| Power BI | interactive dashboard for non-technical users |

**Data cleaning decisions.** Blank `TotalCharges` set to 0 only where tenure = 0 (the script fails if a blank appears elsewhere); "No internet/phone service" merged into "No" because `InternetService`/`PhoneService` already carry that information; `SeniorCitizen` converted to Yes/No; features `TenureGroup`, `NumAddOnServices`, `AvgMonthlySpend` derived without using the target; validation assertions (unique IDs, no nulls, ranges, logical consistency) run on every execution.

## 5. Exploratory data analysis: key findings

Full chart-by-chart analysis (observations, insight and business interpretation for each of the nine required analyses) is in `outputs/reports/EDA_Report.md`.


![Churn rate by contract type](../figures/02_churn_by_contract.png)

*Churn rate by contract type*

![Churn by tenure: distribution, tenure group and 6-month bands](../figures/03_churn_by_tenure.png)

*Churn by tenure: distribution, tenure group and 6-month bands*

| Dimension | Highest-risk group | Churn rate | Comparison |
|---|---|---|---|
| Contract | Month-to-month | 42.71% | one year 11.27%, two year 2.83% |
| Tenure | 0-12 months | 47.44% | 49-72 months 9.51% |
| Payment method | Electronic check | 45.29% | other methods 15.24-19.11% |
| Internet service | Fiber optic | 41.89% | DSL 18.96%, none 7.40% |
| Senior citizen | Senior | 41.68% | non-senior 23.61% |
| Household | Single, no dependents | 34.24% | partner + dependents 14.24% |
| Add-ons (internet customers) | No online security | 41.77% | with online security 14.61% |
| Combination | Month-to-month + fiber + no tech support | 57.52% (1,796 customers) | company average 26.54% |

![Churn across service combinations](../figures/09_service_combinations.png)

*Churn across service combinations*

![Strength of association with churn (Cramer's V / |r|)](../figures/10_factor_strength.png)

*Strength of association with churn (Cramer's V / |r|)*

**Strongest factors (association):** Contract (0.41); tenure / TenureGroup (0.35); InternetService (0.32); PaymentMethod (0.30); TotalCharges (0.20); MonthlyCharges (0.19). Gender and phone service show no statistically significant association. Because contract, tenure and payment method overlap, the key drivers were re-checked inside the month-to-month segment, where electronic check, fiber, seniors and missing security/support add-ons all remain elevated.

## 6. Churn prediction model

**Design.** Stratified 80/20 split (5,634 train / 1,409 test, identical 26.54% churn in both); preprocessing inside a `Pipeline`; 5-fold stratified CV on the training set to tune hyper-parameters (ROC-AUC); class imbalance handled with `class_weight`; model selected by training-CV ROC-AUC, so the test set never influenced the choice; no identifier, target or redundant derived column in the features.

**Test-set results (threshold 0.50):**


| Model               |   CV ROC-AUC (train) |   Accuracy |   Precision |   Recall |     F1 |   ROC-AUC |   PR-AUC |
|:--------------------|---------------------:|-----------:|------------:|---------:|-------:|----------:|---------:|
| Logistic Regression |               0.8462 |     0.7395 |      0.5060 |   0.7834 | 0.6149 |    0.8410 |   0.6285 |
| Decision Tree       |               0.8312 |     0.7559 |      0.5266 |   0.7941 | 0.6333 |    0.8362 |   0.6207 |
| Random Forest       |               0.8486 |     0.7587 |      0.5304 |   0.7941 | 0.6360 |    0.8464 |   0.6557 |

*Majority-class baseline accuracy on the test set: 0.7346.*

![Confusion matrices on the test set](../figures/12_confusion_matrices.png)

*Confusion matrices on the test set*

![ROC and precision-recall curves on the test set](../figures/13_roc_pr_curves.png)

*ROC and precision-recall curves on the test set*

**Reading the results**

- **Accuracy is not the headline.** Always predicting "no churn" scores **73.5%** accuracy on the test set (with 0% recall), so the models' 74-76% accuracy is barely above that baseline. The useful numbers are recall, F1 and ROC-AUC.
- All three models detect about **78-79% of churners** (recall 0.783 to 0.794) with precision of **0.51-0.53**: roughly one in two flagged customers really churns. This is the expected trade-off of class-weighted models: they favour catching churners over avoiding false alarms.
- **Random Forest** has the best cross-validated ROC-AUC on the training data (0.8486) and was selected by that pre-defined rule; on the untouched test set it scores accuracy 0.759, precision 0.530, recall 0.794, F1 0.636, ROC-AUC 0.846. Its confusion matrix: 772 true negatives, 263 false positives, 77 false negatives, 297 true positives (297 of 374 churners caught).
- **The models are close.** Logistic Regression reaches test ROC-AUC 0.841 vs 0.846 for Random Forest, a difference too small to call decisive. Logistic Regression is simpler and fully explainable, which is a legitimate reason to prefer it in production; the Decision Tree (AUC 0.836) is the easiest to read but the weakest.
- The test set (1,409 customers, 374 churners) is modest in size: the standard error of ROC-AUC is roughly 0.01 and of recall roughly 0.02, so small differences between models should not be over-interpreted.

![Feature importance: permutation, Random Forest impurity, Logistic Regression coefficients](../figures/14_feature_importance.png)

*Feature importance: permutation, Random Forest impurity, Logistic Regression coefficients*

**Which features drive the predictions?**

- **Permutation importance** (drop in test ROC-AUC when a feature is shuffled; Random Forest): `Contract` 0.090, `InternetService` 0.040, `tenure` 0.032, `TotalCharges` 0.013, `MonthlyCharges` 0.006, `PaymentMethod` 0.004; every other feature is about 0.001 or less. Contract, internet service and tenure carry the predictive signal, which agrees with the EDA ranking.
- `PaymentMethod` ranks lower here than in the EDA. This is expected: electronic check is concentrated among month-to-month customers, so once contract and tenure are known it adds little *extra* predictive power. Permutation importance also splits credit between correlated features, so each is somewhat understated.
- **Logistic Regression coefficients need caution.** `MonthlyCharges` has a *negative* coefficient and `PhoneService` / `NumAddOnServices` positive ones, which contradicts the simple EDA relationships. This is multicollinearity (monthly charge is almost a sum of the services subscribed; `TotalCharges` is about tenure x monthly charge), so individual coefficients should not be read in isolation, and the coefficient on price does **not** mean that raising prices reduces churn. The robust, consistent signals are fiber optic (odds ratio about 6.7, holding the other features fixed), no internet service (about 0.07), tenure (about 0.31 per +1 standard deviation), two-year contract (about 0.33) and online security (about 0.57).
- A depth-3 Decision Tree (below) shows the same story in rules: contract type first, then internet service and tenure.

## 7. Customer churn-risk segmentation


**Risk segmentation**

Churn probabilities come from a *calibrated* Random Forest (sigmoid calibration) and are **out-of-fold**: each customer is scored by a model that never saw their own label. Tiers use fixed, explainable cut-offs set before looking at results:

| Tier | Rule | Meaning |
|---|---|---|
| Low | probability < 0.25 | below the 26.5% company base rate |
| Medium | 0.25 <= probability < 0.50 | around or above base rate, less likely than not to churn |
| High | probability >= 0.50 | at least as likely to churn as not |

| Tier | Customers | Observed churn (out-of-fold, all) | Observed churn (held-out test) |
|---|---|---|---|
| Low | 4,170 (59.2%) | 8.9% | 8.7% (832 customers) |
| Medium | 1,226 (17.4%) | 35.8% | 35.6% (253 customers) |
| High | 1,647 (23.4%) | 64.3% | 65.4% (324 customers) |

- **The tiers separate cleanly and the probabilities are well calibrated** (average predicted 8.5% / 36.5% / 64.9% vs observed 8.9% / 35.8% / 64.3%).
- The High tier is 23.4% of customers but holds **56.7%** of all churners; High + Medium cover about 80% of churners with 40.8% of customers. The Low tier still contains 371 churners (about 20%), so no model finds everyone.
- Profile of the High tier: **100% month-to-month**, 83% fiber optic, 71.5% pay by electronic check, 90.5% have no tech support, median tenure 5 months.
- **Revenue:** expected monthly revenue at risk among customers who have not churned yet is **$67,467** (probability x monthly charge). The 588 active High-risk customers (all month-to-month) pay $44,920/month in total, with $28,100 of that expected to be lost.

![Risk tiers, out-of-fold probability distribution and calibration](../figures/16_risk_tiers.png)

*Risk tiers, out-of-fold probability distribution and calibration*

## 8. SQL and database implementation

Five normalised tables (`customers`, `services`, `billing`, `churn_status`, `churn_risk_scores`) with primary/foreign keys and CHECK constraints, indexes on the grouping columns, a staging table and the view `v_customer_360`. The ten queries in `sql/03_analysis_queries.sql` cover the seven required questions plus revenue by contract, segment ranking (CTE + window function) and a retention target list. Row counts reconcile across all tables, and the headline SQL results were asserted equal to independent pandas calculations.

**SQL results (PostgreSQL, validated against pandas).** All ten queries return figures identical to the Python analysis: overall churn 26.54% (1,869 / 7,043); contract churn 42.71% / 11.27% / 2.83%; electronic check 45.29%; and a monthly revenue loss of **$139,130.85** from churned customers (30.5% of the $456,116.60 monthly revenue base, an annualised $1.67 million), averaging **$74.44 per churned customer**. Month-to-month contracts account for **86.9%** of the lost revenue ($120,847/month). Customers in the top quartile of monthly charges (>= $89.85) churn at 32.75% vs 24.45% for the rest. The top-ranked multi-factor segment is month-to-month + fiber + no tech support (1,796 customers, 57.52% churn, $153,547 monthly revenue).

## 9. Dashboard

A `.pbix` file has to be authored in Power BI Desktop, so the project ships a ready-to-load data model, DAX measures, a theme and a step-by-step guide, with expected KPI values for verification (`dashboard/`). The preview below is rendered in Python from the same data.


![Dashboard layout preview (Python-rendered; the Power BI file is a manual step)](../figures/17_dashboard_preview.png)

*Dashboard layout preview (Python-rendered; the Power BI file is a manual step)*

## 10. Business recommendations

Every recommendation is tied to a measured finding.


**1. Move month-to-month customers onto 12-24 month terms**

* *Evidence:* Month-to-month churn is 42.71% vs 11.27% (one year) and 2.83% (two year); this segment is 55% of customers, 88.6% of churners and 86.9% ($120,847/month) of lost revenue. All 588 active High-risk customers are month-to-month.
* *Action:* Offer a bill credit, a free add-on or a price lock in exchange for a 12-month commitment, starting with the active High-risk list. Test the offer against a control group to measure the true lift, since loyal customers may already prefer long contracts.

**2. Fix the first year with a structured onboarding programme**

* *Evidence:* Churn is 47.44% in months 0-12 and 54.3% in months 0-5, versus 9.51% after four years; churners' median tenure is 10 months and 55.5% of churners leave within a year.
* *Action:* Welcome call in week 1, a 30-day check-in, a first-bill explanation and a month-3 offer. Prioritise new customers on month-to-month fiber plans.

**3. Bundle online security and tech support for at-risk internet customers**

* *Evidence:* Churn is 14.61% with OnlineSecurity vs 41.77% without, and 15.17% with TechSupport vs 41.64% without. The gap persists within month-to-month internet customers (about 30% vs 50-51%). The month-to-month + fiber + no-tech-support segment is 1,796 customers churning at 57.52%.
* *Action:* Offer a free 3-month trial of both add-ons to that segment, then convert. Streaming add-ons show almost no effect, so do not spend retention budget on them. Run as an A/B test because customers who choose add-ons may already be more engaged.

**4. Migrate electronic-check customers to automatic payment**

* *Evidence:* Electronic check churns at 45.29% vs 15.24%-19.11% for other methods; 33.6% of customers but 57.3% of churners. The gap holds inside month-to-month (53.73% vs 31.58-34.13%) and long contracts (14.95% vs 3.62-5.97%). 404 active High-risk customers on electronic check pay $31,960/month.
* *Action:* Offer a small one-off credit for switching to bank or card autopay, and prompt at the moment of payment. Test whether autopay itself improves retention or merely marks committed customers.

**5. Investigate and improve the fiber-optic proposition**

* *Evidence:* Fiber churns at 41.89% vs 18.96% for DSL and is 69.4% of all churners; the gap persists within month-to-month (54.61% vs 32.22%). Churned fiber customers actually pay slightly less on average ($88.13) than retained ones ($93.93), so a blanket price cut is not supported.
* *Action:* Audit fiber service quality and competitor pricing in high-churn areas, bundle fiber with security and support, and offer price locks to fiber customers who accept longer terms. The dataset has no network-quality or competitor data, so root cause must come from operational data.

**6. Use the risk model for tiered, cost-aware outreach**

* *Evidence:* The High tier is 23.4% of customers but 56.7% of churners (observed churn 64.3%); the Low tier churns at 8.9%. Probabilities are well calibrated.
* *Action:* Score customers weekly. High: proactive call plus the best offer, ordered by expected revenue at risk. Medium: automated email or in-app offers. Low: loyalty recognition and no discounting. Track campaign results to retrain the model.

**7. Targeted support for senior customers and single-person households**

* *Evidence:* Seniors churn at 41.68% vs 23.61% (54.65% vs 39.57% within month-to-month). Single customers without dependents churn at 34.24% vs 14.24% for partner + dependents.
* *Action:* Provide an assisted-support channel and simpler plans for seniors, and family or multi-line bundles for single households. Use age and household only to improve service design, never to vary price or access.

**8. Protect long-tenure customers with low-cost loyalty rewards**

* *Evidence:* Customers with 49-72 months of tenure churn at only 9.51% and two-year contracts at 2.83%.
* *Action:* Reward loyalty with recognition and early-upgrade access rather than discounts: this group is already stable, so heavy incentives would mostly cost margin.

## 11. Limitations

* **Association, not causation.** Contract, tenure, payment method and add-ons are intertwined; the analysis shows what predicts churn, not what would change it. Retention offers should be A/B tested.
* **Snapshot data with no dates.** Churn timing, seasonality and trends cannot be studied, and the model cannot be validated out-of-time (train on past, test on future), which is the real test for a deployed churn model.
* **No complaint, ticket, usage or satisfaction data**, and no competitor or network-quality data. `TechSupport` is a subscribed add-on, not a measure of support contacts.
* **Modest sample.** 7,043 customers (374 churners in the test set) mean that metric differences of about 0.01 to 0.02 between models are within noise.
* **Precision of about 0.53.** About half of the customers flagged as churners at the 0.5 threshold would not have churned, so retention offers to the High tier carry a cost on customers who would have stayed.
* **Scores for already-churned customers are historical.** They are used to validate the tiers; in production only active customers would be scored, and the active High-risk list is the actionable output.
* **Revenue at risk is an expected value** (probability x monthly charge), not a forecast, and ignores customer lifetime value, discounts and acquisition costs.
* **Fairness.** `SeniorCitizen` and `gender` are in the data; gender has no statistically significant association with churn. Demographic attributes should guide service design, not pricing or eligibility decisions.

## 12. Conclusion and next steps

Churn in this dataset is driven mainly by an uncommitted contract, a short relationship, fiber service, electronic-check payment and the absence of security/support services, and a calibrated model can rank customers by risk well enough to focus retention spend on a small, high-value group. Recommended next steps: (1) run controlled retention experiments on the High and Medium tiers; (2) add dated data so the model can be validated out-of-time and retrained as campaigns change behaviour; (3) add complaint, usage and network-quality data; (4) operationalise weekly scoring from the saved model (`models/churn_model.joblib`) into the database and dashboard.
