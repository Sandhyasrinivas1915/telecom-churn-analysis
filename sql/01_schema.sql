-- =====================================================================================
-- Telecom Churn - PostgreSQL schema (3NF-style): one table per business concept
--   customers -> demographics | services -> what they subscribe to | billing -> contract & charges
--   churn_status -> outcome   | churn_risk_scores -> model output
-- Run:  psql -d telco_churn -f sql/01_schema.sql
-- =====================================================================================
DROP VIEW  IF EXISTS v_customer_360;
DROP TABLE IF EXISTS churn_risk_scores, churn_status, billing, services, customers, stg_telco CASCADE;

-- Staging table: raw, flat load of the cleaned+scored CSV (everything as text/numeric, no constraints).
CREATE TABLE stg_telco (
    customerid        TEXT, gender TEXT, seniorcitizen TEXT, partner TEXT, dependents TEXT,
    tenure            INT,  phoneservice TEXT, multiplelines TEXT, internetservice TEXT,
    onlinesecurity    TEXT, onlinebackup TEXT, deviceprotection TEXT, techsupport TEXT,
    streamingtv       TEXT, streamingmovies TEXT, contract TEXT, paperlessbilling TEXT,
    paymentmethod     TEXT, monthlycharges NUMERIC(8,2), totalcharges NUMERIC(10,2), churn TEXT,
    churnflag         INT,  tenuregroup TEXT, numaddonservices INT, avgmonthlyspend NUMERIC(12,4),
    churn_probability NUMERIC(6,4), risk_tier TEXT, revenue_at_risk NUMERIC(10,2)
);

CREATE TABLE customers (
    customer_id    VARCHAR(10) PRIMARY KEY,
    gender         VARCHAR(6)  NOT NULL CHECK (gender IN ('Male', 'Female')),
    is_senior      BOOLEAN     NOT NULL,
    has_partner    BOOLEAN     NOT NULL,
    has_dependents BOOLEAN     NOT NULL
);

CREATE TABLE services (
    customer_id       VARCHAR(10) PRIMARY KEY REFERENCES customers(customer_id) ON DELETE CASCADE,
    phone_service     BOOLEAN     NOT NULL,
    multiple_lines    BOOLEAN     NOT NULL,
    internet_service  VARCHAR(12) NOT NULL CHECK (internet_service IN ('DSL', 'Fiber optic', 'No')),
    online_security   BOOLEAN     NOT NULL,
    online_backup     BOOLEAN     NOT NULL,
    device_protection BOOLEAN     NOT NULL,
    tech_support      BOOLEAN     NOT NULL,
    streaming_tv      BOOLEAN     NOT NULL,
    streaming_movies  BOOLEAN     NOT NULL,
    num_addons        SMALLINT    NOT NULL CHECK (num_addons BETWEEN 0 AND 6)
);

CREATE TABLE billing (
    customer_id       VARCHAR(10) PRIMARY KEY REFERENCES customers(customer_id) ON DELETE CASCADE,
    contract_type     VARCHAR(14) NOT NULL CHECK (contract_type IN ('Month-to-month', 'One year', 'Two year')),
    paperless_billing BOOLEAN     NOT NULL,
    payment_method    VARCHAR(30) NOT NULL,
    tenure_months     SMALLINT    NOT NULL CHECK (tenure_months BETWEEN 0 AND 72),
    tenure_group      VARCHAR(14) NOT NULL,
    monthly_charges   NUMERIC(8,2)  NOT NULL CHECK (monthly_charges > 0),
    total_charges     NUMERIC(10,2) NOT NULL CHECK (total_charges >= 0)
);

CREATE TABLE churn_status (
    customer_id VARCHAR(10) PRIMARY KEY REFERENCES customers(customer_id) ON DELETE CASCADE,
    churned     BOOLEAN NOT NULL
);

CREATE TABLE churn_risk_scores (
    customer_id       VARCHAR(10) PRIMARY KEY REFERENCES customers(customer_id) ON DELETE CASCADE,
    churn_probability NUMERIC(6,4) NOT NULL CHECK (churn_probability BETWEEN 0 AND 1),
    risk_tier         VARCHAR(6)   NOT NULL CHECK (risk_tier IN ('Low', 'Medium', 'High')),
    revenue_at_risk   NUMERIC(10,2) NOT NULL   -- expected monthly revenue loss = probability x monthly charge
);

-- Indexes for the grouping / filtering columns used by the analysis queries
CREATE INDEX idx_billing_contract ON billing (contract_type);
CREATE INDEX idx_billing_payment  ON billing (payment_method);
CREATE INDEX idx_billing_tenure   ON billing (tenure_group);
CREATE INDEX idx_scores_tier      ON churn_risk_scores (risk_tier);
CREATE INDEX idx_services_inet    ON services (internet_service);

-- Convenience view joining everything (one row per customer)
CREATE VIEW v_customer_360 AS
SELECT c.customer_id, c.gender, c.is_senior, c.has_partner, c.has_dependents,
       s.phone_service, s.multiple_lines, s.internet_service, s.online_security, s.online_backup,
       s.device_protection, s.tech_support, s.streaming_tv, s.streaming_movies, s.num_addons,
       b.contract_type, b.paperless_billing, b.payment_method, b.tenure_months, b.tenure_group,
       b.monthly_charges, b.total_charges, cs.churned,
       r.churn_probability, r.risk_tier, r.revenue_at_risk
FROM customers c
JOIN services s           USING (customer_id)
JOIN billing b            USING (customer_id)
JOIN churn_status cs      USING (customer_id)
JOIN churn_risk_scores r  USING (customer_id);
