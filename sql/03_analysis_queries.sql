-- =====================================================================================
-- Business analysis queries (PostgreSQL). Each block starts with "-- name: <id>" so that
-- src/run_sql_queries.py can execute them one by one.
-- =====================================================================================

-- name: q1_overall_churn_rate
-- Business use: headline KPI for the dashboard and for sizing the retention problem.
SELECT COUNT(*)                                   AS total_customers,
       COUNT(*) FILTER (WHERE churned)            AS churned_customers,
       COUNT(*) FILTER (WHERE NOT churned)        AS retained_customers,
       ROUND(100.0 * AVG(churned::int), 2)        AS churn_rate_pct
FROM churn_status;

-- name: q2_churn_by_contract
-- Business use: shows where attrition is concentrated; guides contract-upgrade offers.
SELECT b.contract_type,
       COUNT(*)                                          AS customers,
       SUM(cs.churned::int)                              AS churned,
       ROUND(100.0 * AVG(cs.churned::int), 2)            AS churn_rate_pct,
       ROUND(100.0 * SUM(cs.churned::int) / SUM(SUM(cs.churned::int)) OVER (), 1) AS share_of_all_churners_pct
FROM billing b JOIN churn_status cs USING (customer_id)
GROUP BY b.contract_type
ORDER BY churn_rate_pct DESC;

-- name: q3_churn_by_tenure_group
-- Business use: identifies the lifecycle stage with the highest risk (onboarding window).
SELECT b.tenure_group,
       COUNT(*)                               AS customers,
       SUM(cs.churned::int)                   AS churned,
       ROUND(100.0 * AVG(cs.churned::int), 2) AS churn_rate_pct
FROM billing b JOIN churn_status cs USING (customer_id)
GROUP BY b.tenure_group
ORDER BY MIN(b.tenure_months);

-- name: q4a_high_monthly_charge_summary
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

-- name: q4b_top_15_highest_monthly_charges
-- Business use: concrete list of the highest-value accounts for account-management attention.
SELECT customer_id, contract_type, internet_service, monthly_charges, tenure_months, churned, risk_tier
FROM v_customer_360
ORDER BY monthly_charges DESC, customer_id
LIMIT 15;

-- name: q5_churn_by_payment_method
-- Business use: flags payment methods linked to attrition (candidates for autopay migration).
SELECT b.payment_method,
       COUNT(*)                               AS customers,
       SUM(cs.churned::int)                   AS churned,
       ROUND(100.0 * AVG(cs.churned::int), 2) AS churn_rate_pct
FROM billing b JOIN churn_status cs USING (customer_id)
GROUP BY b.payment_method
ORDER BY churn_rate_pct DESC;

-- name: q6a_risk_tier_summary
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

-- name: q6b_top_20_high_risk_customers
-- Business use: call list for the retention team (highest expected revenue loss first).
-- Only customers who have NOT yet churned are actionable.
SELECT customer_id, contract_type, internet_service, payment_method, tenure_months,
       monthly_charges, ROUND(churn_probability, 3) AS churn_probability, revenue_at_risk
FROM v_customer_360
WHERE risk_tier = 'High' AND NOT churned
ORDER BY revenue_at_risk DESC, customer_id
LIMIT 20;

-- name: q7_monthly_revenue_lost_to_churn
-- Business use: quantifies the recurring revenue already lost (monthly charges of churned customers).
SELECT COUNT(*)                                              AS churned_customers,
       ROUND(SUM(b.monthly_charges), 2)                      AS monthly_revenue_lost,
       ROUND(AVG(b.monthly_charges), 2)                      AS avg_monthly_revenue_per_churned_customer,
       ROUND(100.0 * SUM(b.monthly_charges) /
             (SELECT SUM(monthly_charges) FROM billing), 2)  AS pct_of_total_monthly_revenue,
       ROUND(12 * SUM(b.monthly_charges), 2)                 AS annualised_revenue_lost
FROM billing b JOIN churn_status cs USING (customer_id)
WHERE cs.churned;

-- name: q8_revenue_lost_by_contract
-- Business use: where the lost revenue comes from (extends Q7).
SELECT b.contract_type, COUNT(*) AS churned_customers,
       ROUND(SUM(b.monthly_charges), 2) AS monthly_revenue_lost,
       ROUND(100.0 * SUM(b.monthly_charges) / SUM(SUM(b.monthly_charges)) OVER (), 1) AS pct_of_lost_revenue
FROM billing b JOIN churn_status cs USING (customer_id)
WHERE cs.churned
GROUP BY b.contract_type
ORDER BY monthly_revenue_lost DESC;

-- name: q9_highest_risk_segments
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

-- name: q10_retention_target_list_summary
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
