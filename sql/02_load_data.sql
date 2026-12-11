-- =====================================================================================
-- Transform staging data into the normalised tables.
-- Prerequisite: stg_telco is filled (done automatically by src/load_database.py, or manually:
--   \copy stg_telco FROM 'data/processed/telco_db_load.csv' WITH (FORMAT csv, HEADER true)
-- =====================================================================================
BEGIN;
TRUNCATE churn_risk_scores, churn_status, billing, services, customers CASCADE;

INSERT INTO customers
SELECT customerid, gender, seniorcitizen = 'Yes', partner = 'Yes', dependents = 'Yes' FROM stg_telco;

INSERT INTO services
SELECT customerid, phoneservice = 'Yes', multiplelines = 'Yes', internetservice, onlinesecurity = 'Yes',
       onlinebackup = 'Yes', deviceprotection = 'Yes', techsupport = 'Yes', streamingtv = 'Yes',
       streamingmovies = 'Yes', numaddonservices FROM stg_telco;

INSERT INTO billing
SELECT customerid, contract, paperlessbilling = 'Yes', paymentmethod, tenure, tenuregroup,
       monthlycharges, totalcharges FROM stg_telco;

INSERT INTO churn_status SELECT customerid, churn = 'Yes' FROM stg_telco;

INSERT INTO churn_risk_scores SELECT customerid, churn_probability, risk_tier, revenue_at_risk FROM stg_telco;
COMMIT;
ANALYZE;
