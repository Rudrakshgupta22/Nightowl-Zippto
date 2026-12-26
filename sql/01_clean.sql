-- Zippto Night Owl — Phase 1 Data Cleaning SQL (SQLite compatible)
-- Assumes raw source CSVs are loaded into:
--   raw_orders, raw_customers, raw_stores, raw_riders, raw_experiment_assignment
-- Preserves raw tables unchanged and builds staged analytical tables.

DROP TABLE IF EXISTS orders_normalized;
DROP TABLE IF EXISTS orders_dedup;
DROP TABLE IF EXISTS orders_non_test;
DROP TABLE IF EXISTS orders_delivered;
DROP TABLE IF EXISTS refund_transactions;
DROP TABLE IF EXISTS orders_cancelled;

-- 1. Normalize timestamps to IST (legacy_pos UTC +05:30; app already IST)
--    and standardize city spellings after trimming whitespace.
CREATE TABLE orders_normalized AS
SELECT
    order_id,
    customer_id,
    store_id,
    rider_id,
    city AS raw_city,
    CASE LOWER(TRIM(city))
        WHEN 'bengaluru' THEN 'Bengaluru'
        WHEN 'bangalore' THEN 'Bengaluru'
        WHEN 'blr' THEN 'Bengaluru'
        WHEN 'mumbai' THEN 'Mumbai'
        WHEN 'bombay' THEN 'Mumbai'
        WHEN 'gurugram' THEN 'Gurugram'
        WHEN 'gurgaon' THEN 'Gurugram'
        WHEN 'hyderabad' THEN 'Hyderabad'
        WHEN 'hyd' THEN 'Hyderabad'
        ELSE NULL
    END AS city,
    created_at AS raw_created_at,
    CASE
        WHEN source_system = 'legacy_pos' THEN
            STRFTIME(
                '%Y-%m-%d %H:%M:%S',
                DATETIME(REPLACE(REPLACE(created_at, 'T', ' '), 'Z', ''), '+5 hours', '+30 minutes')
            )
        WHEN source_system = 'app' THEN
            STRFTIME('%Y-%m-%d %H:%M:%S', DATETIME(created_at))
        ELSE NULL
    END AS created_at_ist,
    source_system,
    status,
    CAST(gmv AS REAL) AS gmv,
    CAST(discount AS REAL) AS discount,
    CAST(delivery_fee AS REAL) AS delivery_fee,
    promo_code,
    CAST(promised_minutes AS INTEGER) AS promised_minutes,
    CAST(delivered_minutes AS REAL) AS delivered_minutes,
    CASE
        WHEN LOWER(CAST(is_test AS TEXT)) IN ('1', 'true') THEN 1
        ELSE 0
    END AS is_test
FROM raw_orders;

-- 2. Deduplicate transaction rows by order_id (keeping first occurrence).
--    Refund IDs end in '-R', so they are not treated as duplicates of parent orders.
CREATE TABLE orders_dedup AS
WITH ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY rowid) AS rn
    FROM orders_normalized
)
SELECT
    order_id,
    customer_id,
    store_id,
    rider_id,
    raw_city,
    city,
    raw_created_at,
    created_at_ist,
    source_system,
    status,
    gmv,
    discount,
    delivery_fee,
    promo_code,
    promised_minutes,
    delivered_minutes,
    is_test
FROM ranked
WHERE rn = 1;

-- 3. Exclude QA/test records using is_test.
CREATE TABLE orders_non_test AS
SELECT *
FROM orders_dedup
WHERE is_test = 0;

-- 4. Retain DELIVERED orders for business analysis with IST time & SLA flags.
CREATE TABLE orders_delivered AS
SELECT
    order_id,
    customer_id,
    store_id,
    rider_id,
    raw_city,
    city,
    raw_created_at,
    created_at_ist,
    DATE(created_at_ist) AS order_date_ist,
    CAST(STRFTIME('%H', created_at_ist) AS INTEGER) AS order_hour_ist,
    CASE
        WHEN CAST(STRFTIME('%H', created_at_ist) AS INTEGER) BETWEEN 0 AND 3 THEN 1
        ELSE 0
    END AS is_night,
    CASE
        WHEN created_at_ist >= '2026-09-28 00:00:00' THEN 1
        ELSE 0
    END AS is_since_launch,
    source_system,
    status,
    gmv,
    discount,
    delivery_fee,
    promo_code,
    promised_minutes,
    delivered_minutes,
    CASE
        WHEN delivered_minutes <= promised_minutes THEN 1
        ELSE 0
    END AS is_on_time,
    is_test
FROM orders_non_test
WHERE status = 'DELIVERED';

-- 5. Preserve REFUNDED rows as a separate negative transaction table,
--    linked to parent delivered orders by stripping '-R' and attributing
--    city and IST order time from the parent order.
CREATE TABLE refund_transactions AS
SELECT
    r.order_id,
    SUBSTR(r.order_id, 1, LENGTH(r.order_id) - 2) AS parent_order_id,
    r.customer_id,
    r.store_id,
    r.rider_id,
    r.city,
    r.created_at_ist AS refund_created_at_ist,
    p.city AS parent_city,
    p.created_at_ist AS parent_created_at_ist,
    p.order_date_ist AS parent_order_date_ist,
    p.order_hour_ist AS parent_order_hour_ist,
    p.is_night AS parent_is_night,
    p.is_since_launch AS parent_is_since_launch,
    r.source_system,
    r.status,
    r.gmv,
    r.discount,
    r.delivery_fee,
    r.promo_code,
    r.is_test
FROM orders_non_test r
LEFT JOIN orders_delivered p
    ON SUBSTR(r.order_id, 1, LENGTH(r.order_id) - 2) = p.order_id
WHERE r.status = 'REFUNDED';

-- 6. Preserve CANCELLED orders separately for auditability.
CREATE TABLE orders_cancelled AS
SELECT
    *,
    DATE(created_at_ist) AS order_date_ist,
    CAST(STRFTIME('%H', created_at_ist) AS INTEGER) AS order_hour_ist,
    CASE
        WHEN CAST(STRFTIME('%H', created_at_ist) AS INTEGER) BETWEEN 0 AND 3 THEN 1
        ELSE 0
    END AS is_night,
    CASE
        WHEN created_at_ist >= '2026-09-28 00:00:00' THEN 1
        ELSE 0
    END AS is_since_launch
FROM orders_non_test
WHERE status = 'CANCELLED';

-- 7. Stage-by-stage row-count reconciliation query.
SELECT 'raw_orders' AS stage, COUNT(*) AS row_count FROM raw_orders
UNION ALL
SELECT 'orders_normalized', COUNT(*) FROM orders_normalized
UNION ALL
SELECT 'orders_dedup', COUNT(*) FROM orders_dedup
UNION ALL
SELECT 'orders_non_test', COUNT(*) FROM orders_non_test
UNION ALL
SELECT 'orders_delivered', COUNT(*) FROM orders_delivered
UNION ALL
SELECT 'refund_transactions', COUNT(*) FROM refund_transactions
UNION ALL
SELECT 'orders_cancelled', COUNT(*) FROM orders_cancelled;
