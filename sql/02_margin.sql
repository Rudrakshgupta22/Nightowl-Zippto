-- Zippto Night Owl — Phase 2 Unit Economics & Store-Night Allocation (SQLite)
-- Assumes tables loaded:
--   orders_delivered, refund_transactions, stores, riders, customers,
--   experiment_assignment, cost_rider_by_hour, cost_parameters, cleaning_audit

DROP TABLE IF EXISTS order_financials;
DROP TABLE IF EXISTS store_night_calendar;
DROP TABLE IF EXISTS order_financials_allocated;
DROP TABLE IF EXISTS city_night_profitability;
DROP TABLE IF EXISTS hour_band_profitability;
DROP TABLE IF EXISTS store_night_summary;

-- 1. Order-level net GMV, revenue, rider cost, packaging cost, and variable contribution
CREATE TABLE order_financials AS
WITH refund_by_parent AS (
    SELECT
        parent_order_id AS order_id,
        SUM(gmv) AS refund_gmv
    FROM refund_transactions
    GROUP BY parent_order_id
),
params AS (
    SELECT
        gross_margin_on_goods,
        packaging_cost_per_order,
        night_store_cost_per_store_per_night_inr
    FROM cost_parameters
)
SELECT
    o.order_id,
    o.customer_id,
    o.store_id,
    o.rider_id,
    o.city,
    o.created_at_ist,
    o.order_date_ist,
    o.order_hour_ist,
    o.is_night,
    o.is_since_launch,
    o.is_on_time,
    o.gmv,
    o.discount,
    o.delivery_fee,
    COALESCE(r.refund_gmv, 0.0) AS refund_gmv,
    o.gmv + COALESCE(r.refund_gmv, 0.0) AS net_gmv,
    p.gross_margin_on_goods * (o.gmv - o.discount) AS gross_goods_contribution,
    p.gross_margin_on_goods * COALESCE(r.refund_gmv, 0.0) AS refund_goods_reversal,
    p.gross_margin_on_goods * (o.gmv - o.discount + COALESCE(r.refund_gmv, 0.0)) AS net_goods_contribution,
    p.gross_margin_on_goods * (o.gmv - o.discount + COALESCE(r.refund_gmv, 0.0)) + o.delivery_fee AS net_revenue,
    cr.rider_cost_per_order AS rider_cost,
    p.packaging_cost_per_order AS packaging_cost,
    (
        p.gross_margin_on_goods * (o.gmv - o.discount + COALESCE(r.refund_gmv, 0.0))
        + o.delivery_fee
        - cr.rider_cost_per_order
        - p.packaging_cost_per_order
    ) AS variable_contribution,
    CASE
        WHEN o.order_hour_ist BETWEEN 0 AND 1 THEN '00:00-01:59'
        WHEN o.order_hour_ist BETWEEN 2 AND 3 THEN '02:00-03:59'
        WHEN o.order_hour_ist BETWEEN 4 AND 11 THEN '04:00-11:59'
        WHEN o.order_hour_ist BETWEEN 12 AND 17 THEN '12:00-17:59'
        ELSE '18:00-23:59'
    END AS hour_band
FROM orders_delivered o
CROSS JOIN params p
LEFT JOIN refund_by_parent r
    ON o.order_id = r.order_id
LEFT JOIN cost_rider_by_hour cr
    ON o.order_hour_ist = cr.hour;

-- 2. Complete store-night calendar (16 night-enabled stores x 57 calendar days = 912 records)
--    Covers 2026-09-28 through 2026-11-23 inclusive, retaining zero-order store-nights.
CREATE TABLE store_night_calendar AS
WITH RECURSIVE date_spine(order_date_ist) AS (
    SELECT '2026-09-28'
    UNION ALL
    SELECT DATE(order_date_ist, '+1 day')
    FROM date_spine
    WHERE order_date_ist < '2026-11-23'
),
night_stores AS (
    SELECT store_id, city
    FROM stores
    WHERE night_enabled = 1
),
store_night_orders AS (
    SELECT
        store_id,
        order_date_ist,
        COUNT(*) AS night_orders,
        SUM(gmv) AS gross_gmv,
        SUM(refund_gmv) AS refund_gmv,
        SUM(net_gmv) AS net_gmv,
        SUM(discount) AS discounts,
        SUM(delivery_fee) AS delivery_fees,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost,
        SUM(variable_contribution) AS variable_contribution
    FROM order_financials
    WHERE is_since_launch = 1 AND is_night = 1
    GROUP BY store_id, order_date_ist
),
params AS (
    SELECT night_store_cost_per_store_per_night_inr AS store_night_cost
    FROM cost_parameters
)
SELECT
    ns.store_id,
    ns.city,
    ds.order_date_ist,
    COALESCE(sno.night_orders, 0) AS night_orders,
    COALESCE(sno.gross_gmv, 0.0) AS gross_gmv,
    COALESCE(sno.refund_gmv, 0.0) AS refund_gmv,
    COALESCE(sno.net_gmv, 0.0) AS net_gmv,
    COALESCE(sno.discounts, 0.0) AS discounts,
    COALESCE(sno.delivery_fees, 0.0) AS delivery_fees,
    COALESCE(sno.net_revenue, 0.0) AS net_revenue,
    COALESCE(sno.rider_cost, 0.0) AS rider_cost,
    COALESCE(sno.packaging_cost, 0.0) AS packaging_cost,
    COALESCE(sno.variable_contribution, 0.0) AS variable_contribution,
    p.store_night_cost,
    CASE
        WHEN COALESCE(sno.night_orders, 0) = 0 THEN 1
        ELSE 0
    END AS is_zero_order_night,
    CASE
        WHEN COALESCE(sno.night_orders, 0) > 0 THEN p.store_night_cost / sno.night_orders
        ELSE 0.0
    END AS allocated_cost_per_order,
    CASE
        WHEN COALESCE(sno.night_orders, 0) > 0 THEN p.store_night_cost
        ELSE 0.0
    END AS allocated_store_cost_total,
    CASE
        WHEN COALESCE(sno.night_orders, 0) = 0 THEN p.store_night_cost
        ELSE 0.0
    END AS unallocated_zero_order_cost,
    COALESCE(sno.variable_contribution, 0.0) - p.store_night_cost AS net_contribution
FROM night_stores ns
CROSS JOIN date_spine ds
CROSS JOIN params p
LEFT JOIN store_night_orders sno
    ON ns.store_id = sno.store_id
    AND ds.order_date_ist = sno.order_date_ist;

-- 3. Order-level table with allocated night store cost
CREATE TABLE order_financials_allocated AS
SELECT
    ofin.*,
    CASE
        WHEN ofin.is_since_launch = 1 AND ofin.is_night = 1
            THEN COALESCE(snc.allocated_cost_per_order, 0.0)
        ELSE 0.0
    END AS allocated_store_cost,
    ofin.variable_contribution - CASE
        WHEN ofin.is_since_launch = 1 AND ofin.is_night = 1
            THEN COALESCE(snc.allocated_cost_per_order, 0.0)
        ELSE 0.0
    END AS contribution_after_store_cost
FROM order_financials ofin
LEFT JOIN store_night_calendar snc
    ON ofin.store_id = snc.store_id
    AND ofin.order_date_ist = snc.order_date_ist;

-- 4. City-level night profitability (includes zero-order store-nights)
CREATE TABLE city_night_profitability AS
SELECT
    city,
    COUNT(*) AS store_nights,
    SUM(is_zero_order_night) AS zero_order_store_nights,
    SUM(night_orders) AS night_orders,
    SUM(gross_gmv) AS gross_gmv,
    SUM(refund_gmv) AS refund_gmv,
    SUM(net_gmv) AS net_gmv,
    SUM(net_revenue) AS net_revenue,
    SUM(rider_cost) AS rider_cost,
    SUM(packaging_cost) AS packaging_cost,
    SUM(variable_contribution) AS variable_contribution,
    SUM(store_night_cost) AS total_store_cost,
    SUM(net_contribution) AS net_contribution,
    SUM(variable_contribution) / SUM(night_orders) AS var_cm_per_order,
    SUM(net_contribution) / SUM(night_orders) AS cm_per_order,
    2300.0 / (SUM(variable_contribution) / SUM(night_orders)) AS breakeven_orders_per_store_night
FROM store_night_calendar
GROUP BY city
ORDER BY cm_per_order ASC;

-- 5. Hour-band profitability since launch + unallocated zero-order store-night reconciliation row
CREATE TABLE hour_band_profitability AS
SELECT
    hour_band,
    COUNT(*) AS orders,
    SUM(gmv) AS gross_gmv,
    SUM(refund_gmv) AS refund_gmv,
    SUM(net_gmv) AS net_gmv,
    SUM(net_revenue) AS net_revenue,
    SUM(rider_cost) AS rider_cost,
    SUM(packaging_cost) AS packaging_cost,
    SUM(variable_contribution) AS variable_contribution,
    SUM(allocated_store_cost) AS allocated_store_cost,
    SUM(variable_contribution) - SUM(allocated_store_cost) AS net_contribution,
    (SUM(variable_contribution) - SUM(allocated_store_cost)) / COUNT(*) AS cm_per_order
FROM order_financials_allocated
WHERE is_since_launch = 1
GROUP BY hour_band
UNION ALL
SELECT
    'Unallocated (Zero-order store-nights)' AS hour_band,
    0 AS orders,
    0.0 AS gross_gmv,
    0.0 AS refund_gmv,
    0.0 AS net_gmv,
    0.0 AS net_revenue,
    0.0 AS rider_cost,
    0.0 AS packaging_cost,
    0.0 AS variable_contribution,
    SUM(unallocated_zero_order_cost) AS allocated_store_cost,
    -SUM(unallocated_zero_order_cost) AS net_contribution,
    NULL AS cm_per_order
FROM store_night_calendar
WHERE is_zero_order_night = 1;

-- 6. Store-level night summary (across 57 calendar nights per store)
CREATE TABLE store_night_summary AS
SELECT
    store_id,
    city,
    COUNT(*) AS store_nights,
    SUM(CASE WHEN is_zero_order_night = 0 THEN 1 ELSE 0 END) AS active_store_nights,
    SUM(is_zero_order_night) AS zero_order_nights,
    SUM(night_orders) AS night_orders,
    SUM(gross_gmv) AS gross_gmv,
    SUM(refund_gmv) AS refund_gmv,
    SUM(net_gmv) AS net_gmv,
    SUM(net_revenue) AS net_revenue,
    SUM(variable_contribution) AS variable_contribution,
    SUM(store_night_cost) AS total_store_cost,
    SUM(net_contribution) AS net_contribution,
    SUM(variable_contribution) / SUM(night_orders) AS var_cm_per_order,
    SUM(net_contribution) / SUM(night_orders) AS cm_per_order,
    CAST(SUM(night_orders) AS REAL) / COUNT(*) AS actual_orders_per_night,
    2300.0 / (SUM(variable_contribution) / SUM(night_orders)) AS breakeven_orders_per_night
FROM store_night_calendar
GROUP BY store_id, city
ORDER BY cm_per_order ASC;
