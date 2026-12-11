# SQL Query Results

Executed on PostgreSQL against `telco_churn` (7,043 customers). Results regenerate with `python src/run_sql_queries.py`; all headline figures were cross-checked against pandas.

## q1_overall_churn_rate

```sql
-- Business use: headline KPI for the dashboard and for sizing the retention problem.
SELECT COUNT(*)                                   AS total_customers,
       COUNT(*) FILTER (WHERE churned)            AS churned_customers,
       COUNT(*) FILTER (WHERE NOT churned)        AS retained_customers,
       ROUND(100.0 * AVG(churned::int), 2)        AS churn_rate_pct
FROM churn_status;
```

|   total_customers |   churned_customers |   retained_customers |   churn_rate_pct |
|------------------:|--------------------:|---------------------:|-----------------:|
|              7043 |                1869 |                 5174 |            26.54 |

## q2_churn_by_contract

```sql
-- Business use: shows where attrition is concentrated; guides contract-upgrade offers.
SELECT b.contract_type,
       COUNT(*)                                          AS customers,
       SUM(cs.churned::int)                              AS churned,
       ROUND(100.0 * AVG(cs.churned::int), 2)            AS churn_rate_pct,
       ROUND(100.0 * SUM(cs.churned::int) / SUM(SUM(cs.churned::int)) OVER (), 1) AS share_of_all_churners_pct
FROM billing b JOIN churn_status cs USING (customer_id)
GROUP BY b.contract_type
ORDER BY churn_rate_pct DESC;
```

| contract_type   |   customers |   churned |   churn_rate_pct |   share_of_all_churners_pct |
|:----------------|------------:|----------:|-----------------:|----------------------------:|
| Month-to-month  |        3875 |      1655 |            42.71 |                        88.6 |
| One year        |        1473 |       166 |            11.27 |                         8.9 |
| Two year        |        1695 |        48 |             2.83 |                         2.6 |

## q3_churn_by_tenure_group

```sql
-- Business use: identifies the lifecycle stage with the highest risk (onboarding window).
SELECT b.tenure_group,
       COUNT(*)                               AS customers,
       SUM(cs.churned::int)                   AS churned,
       ROUND(100.0 * AVG(cs.churned::int), 2) AS churn_rate_pct
FROM billing b JOIN churn_status cs USING (customer_id)
GROUP BY b.tenure_group
ORDER BY MIN(b.tenure_months);
```

| tenure_group   |   customers |   churned |   churn_rate_pct |
|:---------------|------------:|----------:|-----------------:|
| 0-12 months    |        2186 |      1037 |            47.44 |
| 13-24 months   |        1024 |       294 |            28.71 |
| 25-48 months   |        1594 |       325 |            20.39 |
| 49-72 months   |        2239 |       213 |             9.51 |

## q4a_high_monthly_charge_summary

```sql
-- Business use: "high charge" is defined as the top quartile (>= 75th percentile) of monthly charges.
-- Compares churn of high-charge customers with everyone else.
WITH threshold AS (
    SELECT percentile_cont(0.75) WITHIN GROUP (ORDER BY monthly_charges) AS p75 FROM billing
)
SELECT (b.monthly_charges >= t.p75)                     AS high_charge_customer,
       ROUND(MIN(t.p75)::numeric, 2)                         AS p75_threshold,
       COUNT(*)                                         AS customers,
       ROUND(AVG(b.monthly_charges), 2)                 AS avg_monthly_charge,
       ROUND(100.0 * AVG(cs.churned::int), 2)           AS churn_rate_pct
FROM billing b CROSS JOIN threshold t JOIN churn_status cs USING (customer_id)
GROUP BY (b.monthly_charges >= t.p75)
ORDER BY high_charge_customer DESC;
```

| high_charge_customer   |   p75_threshold |   customers |   avg_monthly_charge |   churn_rate_pct |
|:-----------------------|----------------:|------------:|---------------------:|-----------------:|
| True                   |           89.85 |        1771 |               100.82 |            32.75 |
| False                  |           89.85 |        5272 |                52.65 |            24.45 |

## q4b_top_15_highest_monthly_charges

```sql
-- Business use: concrete list of the highest-value accounts for account-management attention.
SELECT customer_id, contract_type, internet_service, monthly_charges, tenure_months, churned, risk_tier
FROM v_customer_360
ORDER BY monthly_charges DESC, customer_id
LIMIT 15;
```

| customer_id   | contract_type   | internet_service   |   monthly_charges |   tenure_months | churned   | risk_tier   |
|:--------------|:----------------|:-------------------|------------------:|----------------:|:----------|:------------|
| 7569-NMZYQ    | Two year        | Fiber optic        |            118.75 |              72 | False     | Low         |
| 8984-HPEMB    | Two year        | Fiber optic        |            118.65 |              71 | False     | Low         |
| 5734-EJKXG    | One year        | Fiber optic        |            118.6  |              61 | False     | Low         |
| 5989-AXPUC    | Two year        | Fiber optic        |            118.6  |              68 | False     | Low         |
| 8199-ZLLSA    | One year        | Fiber optic        |            118.35 |              67 | True      | Low         |
| 9924-JPRMC    | Two year        | Fiber optic        |            118.2  |              72 | False     | Low         |
| 2889-FPWRM    | One year        | Fiber optic        |            117.8  |              72 | True      | Low         |
| 3810-DVDQQ    | Two year        | Fiber optic        |            117.6  |              72 | False     | Low         |
| 9739-JLPQJ    | Two year        | Fiber optic        |            117.5  |              72 | False     | Low         |
| 2302-ANTDP    | Month-to-month  | Fiber optic        |            117.45 |              48 | True      | Medium      |
| 6904-JLBGY    | Two year        | Fiber optic        |            117.35 |              72 | False     | Low         |
| 4282-MSACW    | One year        | Fiber optic        |            117.2  |              68 | False     | Low         |
| 6650-BWFRT    | Two year        | Fiber optic        |            117.15 |              72 | False     | Low         |
| 9788-HNGUT    | Two year        | Fiber optic        |            116.95 |              72 | False     | Low         |
| 1488-PBLJN    | Two year        | Fiber optic        |            116.85 |              72 | False     | Low         |

## q5_churn_by_payment_method

```sql
-- Business use: flags payment methods linked to attrition (candidates for autopay migration).
SELECT b.payment_method,
       COUNT(*)                               AS customers,
       SUM(cs.churned::int)                   AS churned,
       ROUND(100.0 * AVG(cs.churned::int), 2) AS churn_rate_pct
FROM billing b JOIN churn_status cs USING (customer_id)
GROUP BY b.payment_method
ORDER BY churn_rate_pct DESC;
```

| payment_method            |   customers |   churned |   churn_rate_pct |
|:--------------------------|------------:|----------:|-----------------:|
| Electronic check          |        2365 |      1071 |            45.29 |
| Mailed check              |        1612 |       308 |            19.11 |
| Bank transfer (automatic) |        1544 |       258 |            16.71 |
| Credit card (automatic)   |        1522 |       232 |            15.24 |

## q6a_risk_tier_summary

```sql
-- Business use: size and value of each risk tier; observed churn validates the model's tiers.
SELECT r.risk_tier,
       COUNT(*)                                        AS customers,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_customers,
       ROUND(100.0 * AVG(cs.churned::int), 2)          AS observed_churn_rate_pct,
       ROUND(AVG(r.churn_probability) * 100, 2)        AS avg_predicted_prob_pct,
       ROUND(SUM(b.monthly_charges), 2)                AS monthly_revenue,
       ROUND(SUM(r.revenue_at_risk), 2)                AS expected_monthly_revenue_at_risk
FROM churn_risk_scores r JOIN churn_status cs USING (customer_id) JOIN billing b USING (customer_id)
GROUP BY r.risk_tier
ORDER BY CASE r.risk_tier WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END;
```

| risk_tier   |   customers |   pct_of_customers |   observed_churn_rate_pct |   avg_predicted_prob_pct |   monthly_revenue |   expected_monthly_revenue_at_risk |
|:------------|------------:|-------------------:|--------------------------:|-------------------------:|------------------:|-----------------------------------:|
| High        |        1647 |               23.4 |                     64.3  |                    64.86 |          128594   |                            83976.2 |
| Medium      |        1226 |               17.4 |                     35.81 |                    36.52 |           85574.2 |                            31529   |
| Low         |        4170 |               59.2 |                      8.9  |                     8.52 |          241948   |                            22966.2 |

## q6b_top_20_high_risk_customers

```sql
-- Business use: call list for the retention team (highest expected revenue loss first).
-- Only customers who have NOT yet churned are actionable.
SELECT customer_id, contract_type, internet_service, payment_method, tenure_months,
       monthly_charges, ROUND(churn_probability, 3) AS churn_probability, revenue_at_risk
FROM v_customer_360
WHERE risk_tier = 'High' AND NOT churned
ORDER BY revenue_at_risk DESC, customer_id
LIMIT 20;
```

| customer_id   | contract_type   | internet_service   | payment_method          |   tenure_months |   monthly_charges |   churn_probability |   revenue_at_risk |
|:--------------|:----------------|:-------------------|:------------------------|----------------:|------------------:|--------------------:|------------------:|
| 6734-GMPVK    | Month-to-month  | Fiber optic        | Electronic check        |               5 |            105.3  |               0.728 |             76.67 |
| 3292-PBZEJ    | Month-to-month  | Fiber optic        | Electronic check        |              11 |            111.4  |               0.687 |             76.48 |
| 9094-AZPHK    | Month-to-month  | Fiber optic        | Electronic check        |              15 |            100.15 |               0.762 |             76.3  |
| 5150-ITWWB    | Month-to-month  | Fiber optic        | Electronic check        |               3 |             94.85 |               0.795 |             75.42 |
| 7145-FEJWU    | Month-to-month  | Fiber optic        | Electronic check        |              12 |            105.3  |               0.71  |             74.74 |
| 5956-YHHRX    | Month-to-month  | Fiber optic        | Electronic check        |              21 |            104.35 |               0.711 |             74.22 |
| 5760-IFJOZ    | Month-to-month  | Fiber optic        | Mailed check            |               3 |            107.95 |               0.673 |             72.69 |
| 9290-SHCMB    | Month-to-month  | Fiber optic        | Electronic check        |              13 |             96.85 |               0.75  |             72.61 |
| 2081-VEYEH    | Month-to-month  | Fiber optic        | Electronic check        |               3 |            107.95 |               0.671 |             72.42 |
| 7577-SWIFR    | Month-to-month  | Fiber optic        | Electronic check        |               1 |             89.25 |               0.81  |             72.27 |
| 4445-ZJNMU    | Month-to-month  | Fiber optic        | Credit card (automatic) |               9 |             99.3  |               0.725 |             72.03 |
| 4298-OYIFC    | Month-to-month  | Fiber optic        | Electronic check        |              15 |            103.45 |               0.696 |             71.97 |
| 1960-UYCNN    | Month-to-month  | Fiber optic        | Electronic check        |              10 |             95.25 |               0.756 |             71.96 |
| 8161-QYMTT    | Month-to-month  | Fiber optic        | Electronic check        |               7 |             94.1  |               0.763 |             71.75 |
| 3320-VEOYC    | Month-to-month  | Fiber optic        | Electronic check        |              14 |             95.6  |               0.748 |             71.55 |
| 4273-MBHYA    | Month-to-month  | Fiber optic        | Electronic check        |               1 |             89.35 |               0.8   |             71.51 |
| 6350-XFYGW    | Month-to-month  | Fiber optic        | Electronic check        |               4 |             94.75 |               0.754 |             71.48 |
| 1393-IMKZG    | Month-to-month  | Fiber optic        | Electronic check        |               1 |             95.85 |               0.745 |             71.41 |
| 0365-BZUWY    | Month-to-month  | Fiber optic        | Electronic check        |              17 |            102.55 |               0.692 |             70.92 |
| 0916-QOFDP    | Month-to-month  | Fiber optic        | Electronic check        |              14 |             95.8  |               0.74  |             70.85 |

## q7_monthly_revenue_lost_to_churn

```sql
-- Business use: quantifies the recurring revenue already lost (monthly charges of churned customers).
SELECT COUNT(*)                                              AS churned_customers,
       ROUND(SUM(b.monthly_charges), 2)                      AS monthly_revenue_lost,
       ROUND(AVG(b.monthly_charges), 2)                      AS avg_monthly_revenue_per_churned_customer,
       ROUND(100.0 * SUM(b.monthly_charges) /
             (SELECT SUM(monthly_charges) FROM billing), 2)  AS pct_of_total_monthly_revenue,
       ROUND(12 * SUM(b.monthly_charges), 2)                 AS annualised_revenue_lost
FROM billing b JOIN churn_status cs USING (customer_id)
WHERE cs.churned;
```

|   churned_customers |   monthly_revenue_lost |   avg_monthly_revenue_per_churned_customer |   pct_of_total_monthly_revenue |   annualised_revenue_lost |
|--------------------:|-----------------------:|-------------------------------------------:|-------------------------------:|--------------------------:|
|                1869 |                 139131 |                                      74.44 |                           30.5 |               1.66957e+06 |

## q8_revenue_lost_by_contract

```sql
-- Business use: where the lost revenue comes from (extends Q7).
SELECT b.contract_type, COUNT(*) AS churned_customers,
       ROUND(SUM(b.monthly_charges), 2) AS monthly_revenue_lost,
       ROUND(100.0 * SUM(b.monthly_charges) / SUM(SUM(b.monthly_charges)) OVER (), 1) AS pct_of_lost_revenue
FROM billing b JOIN churn_status cs USING (customer_id)
WHERE cs.churned
GROUP BY b.contract_type
ORDER BY monthly_revenue_lost DESC;
```

| contract_type   |   churned_customers |   monthly_revenue_lost |   pct_of_lost_revenue |
|:----------------|--------------------:|-----------------------:|----------------------:|
| Month-to-month  |                1655 |               120847   |                  86.9 |
| One year        |                 166 |                14118.5 |                  10.1 |
| Two year        |                  48 |                 4165.3 |                   3   |

## q9_highest_risk_segments

```sql
-- Business use: finds multi-factor customer segments (contract x internet x tech support) that churn most.
-- CTE + window function (RANK) over segments with at least 100 customers.
WITH seg AS (
    SELECT contract_type, internet_service, tech_support,
           COUNT(*) AS customers,
           ROUND(100.0 * AVG(churned::int), 2) AS churn_rate_pct,
           ROUND(SUM(monthly_charges), 2) AS monthly_revenue
    FROM v_customer_360
    GROUP BY contract_type, internet_service, tech_support
    HAVING COUNT(*) >= 100
)
SELECT RANK() OVER (ORDER BY churn_rate_pct DESC) AS risk_rank, *
FROM seg
ORDER BY risk_rank
LIMIT 8;
```

|   risk_rank | contract_type   | internet_service   | tech_support   |   customers |   churn_rate_pct |   monthly_revenue |
|------------:|:----------------|:-------------------|:---------------|------------:|-----------------:|------------------:|
|           1 | Month-to-month  | Fiber optic        | False          |        1796 |            57.52 |          153547   |
|           2 | Month-to-month  | Fiber optic        | True           |         332 |            38.86 |           31634.5 |
|           3 | Month-to-month  | DSL                | False          |         884 |            35.86 |           41987.6 |
|           4 | Month-to-month  | DSL                | True           |         339 |            22.71 |           19430.8 |
|           5 | One year        | Fiber optic        | True           |         226 |            20.35 |           23075.5 |
|           6 | Month-to-month  | No                 | False          |         524 |            18.89 |           10694.6 |
|           7 | One year        | Fiber optic        | False          |         313 |            18.53 |           30166.7 |
|           8 | One year        | DSL                | False          |         244 |             9.84 |           14024.5 |

## q10_retention_target_list_summary

```sql
-- Business use: size of the immediate retention campaign - active high-risk month-to-month customers
-- split by payment method (to prioritise autopay migration offers).
SELECT payment_method,
       COUNT(*)                          AS active_high_risk_customers,
       ROUND(SUM(monthly_charges), 2)    AS monthly_revenue_at_stake,
       ROUND(AVG(churn_probability), 3)  AS avg_churn_probability
FROM v_customer_360
WHERE risk_tier = 'High' AND NOT churned AND contract_type = 'Month-to-month'
GROUP BY payment_method
ORDER BY monthly_revenue_at_stake DESC;
```

| payment_method            |   active_high_risk_customers |   monthly_revenue_at_stake |   avg_churn_probability |
|:--------------------------|-----------------------------:|---------------------------:|------------------------:|
| Electronic check          |                          404 |                   31959.5  |                   0.632 |
| Mailed check              |                           92 |                    5829.95 |                   0.603 |
| Credit card (automatic)   |                           53 |                    4080.25 |                   0.6   |
| Bank transfer (automatic) |                           39 |                    3050.6  |                   0.587 |
