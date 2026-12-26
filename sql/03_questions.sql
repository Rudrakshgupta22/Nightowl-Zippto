-- Zippto Night Owl — Phase 2 Business Questions SQL (SQLite)
-- Depends on tables produced by sql/01_clean.sql and sql/02_margin.sql.

-- Q1: How many delivered orders are there after cleaning (all 16 weeks)?
SELECT COUNT(*) AS delivered_orders
FROM orders_delivered;

-- Q2: What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.
SELECT
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank,
    city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_gmv), 2) AS refund_gmv,
    ROUND(SUM(net_gmv), 2) AS net_gmv
FROM order_financials_allocated
WHERE is_since_launch = 1
GROUP BY city
ORDER BY net_gmv DESC;

-- Q3: What share of orders since launch are night orders (%)?
SELECT
    SUM(is_night) AS night_orders,
    COUNT(*) AS total_orders_since_launch,
    ROUND(100.0 * SUM(is_night) / COUNT(*), 4) AS night_share_pct
FROM orders_delivered
WHERE is_since_launch = 1;

-- Q4: What is the average order value (GMV) of night orders and of day orders since launch?
SELECT
    CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS segment,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(AVG(gmv), 2) AS aov_gmv
FROM orders_delivered
WHERE is_since_launch = 1
GROUP BY is_night
ORDER BY is_night DESC;

-- Q5: What is the on-time % (delivered within the promised minutes) for night and for day orders since launch?
SELECT
    CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS segment,
    SUM(is_on_time) AS on_time_orders,
    COUNT(*) AS delivered_orders,
    ROUND(100.0 * SUM(is_on_time) / COUNT(*), 4) AS on_time_pct
FROM orders_delivered
WHERE is_since_launch = 1
GROUP BY is_night
ORDER BY is_night DESC;

-- Q6: What is the contribution margin per order for night and for day orders since launch
--     (net revenue after discounts, minus rider cost, packaging and night store cost,
--     including store-nights with no orders)?
WITH store_night_total AS (
    SELECT SUM(store_night_cost) AS total_night_store_cost
    FROM store_night_calendar
)
SELECT
    CASE WHEN o.is_night = 1 THEN 'Night' ELSE 'Day' END AS segment,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(o.variable_contribution), 2) AS variable_contribution,
    ROUND(CASE WHEN o.is_night = 1 THEN snt.total_night_store_cost ELSE 0.0 END, 2) AS night_store_cost,
    ROUND(
        SUM(o.variable_contribution)
        - CASE WHEN o.is_night = 1 THEN snt.total_night_store_cost ELSE 0.0 END,
        2
    ) AS net_contribution,
    ROUND(
        (
            SUM(o.variable_contribution)
            - CASE WHEN o.is_night = 1 THEN snt.total_night_store_cost ELSE 0.0 END
        ) / COUNT(*),
        2
    ) AS cm_per_order
FROM order_financials_allocated o
CROSS JOIN store_night_total snt
WHERE o.is_since_launch = 1
GROUP BY o.is_night, snt.total_night_store_cost
ORDER BY o.is_night DESC;

-- Q7: Which city has the most negative contribution margin per night order?
SELECT
    city,
    night_orders,
    ROUND(net_contribution, 2) AS net_contribution,
    ROUND(cm_per_order, 2) AS cm_per_order
FROM city_night_profitability
ORDER BY cm_per_order ASC
LIMIT 1;

-- Q8: What is the night repeat rate: of customers with at least one night order since launch,
--     what % placed 2 or more?
WITH cust_night AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM orders_delivered
    WHERE is_since_launch = 1 AND is_night = 1
    GROUP BY customer_id
)
SELECT
    SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    COUNT(*) AS total_night_customers,
    ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 4) AS night_repeat_rate_pct
FROM cust_night;

-- Q9: What is the refund rate (refunded GMV as % of GMV) for night and for day orders since launch?
--     Refunds are attributed using the parent delivered order's timestamp and city.
SELECT
    CASE WHEN is_night = 1 THEN 'Night' ELSE 'Day' END AS segment,
    ROUND(SUM(ABS(refund_gmv)), 2) AS refunded_gmv_abs,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(100.0 * SUM(ABS(refund_gmv)) / SUM(gmv), 4) AS refund_rate_pct
FROM order_financials_allocated
WHERE is_since_launch = 1
GROUP BY is_night
ORDER BY is_night DESC;

-- Q10: How many duplicate order rows did you remove?
SELECT rows_affected AS duplicate_rows_removed
FROM cleaning_audit
WHERE step = 'deduplicate_orders';

-- Q11: How many raw rows have timestamps stamped in UTC?
SELECT rows_affected AS raw_utc_rows
FROM cleaning_audit
WHERE step = 'normalize_timestamps';

-- Q12: Experiment: how many night orders per assigned user did the free-delivery group and
--      the control group place since launch, and what is the % lift?
WITH user_night AS (
    SELECT
        ea.customer_id,
        ea.experiment_group,
        COALESCE(SUM(CASE WHEN o.is_since_launch = 1 AND o.is_night = 1 THEN 1 ELSE 0 END), 0) AS night_orders
    FROM experiment_assignment ea
    LEFT JOIN orders_delivered o
        ON ea.customer_id = o.customer_id
    GROUP BY ea.customer_id, ea.experiment_group
),
group_stats AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS night_orders,
        1.0 * SUM(night_orders) / COUNT(*) AS orders_per_assigned_user
    FROM user_night
    GROUP BY experiment_group
)
SELECT
    fd.assigned_users AS free_delivery_users,
    fd.night_orders AS free_delivery_night_orders,
    ROUND(fd.orders_per_assigned_user, 6) AS free_delivery_orders_per_user,
    ct.assigned_users AS control_users,
    ct.night_orders AS control_night_orders,
    ROUND(ct.orders_per_assigned_user, 6) AS control_orders_per_user,
    ROUND(
        100.0 * (fd.orders_per_assigned_user - ct.orders_per_assigned_user) / ct.orders_per_assigned_user,
        4
    ) AS lift_pct
FROM group_stats fd
JOIN group_stats ct
    ON fd.experiment_group = 'free_delivery'
    AND ct.experiment_group = 'control';
