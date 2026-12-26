# Zippto Night Owl — Business Questions Answer Table (Phase 2)

All 12 questions are answered on the cleaned dataset (`data/cleaned/`) and cross-validated between Python ([src/questions.py](file:///d:/nightowl/src/questions.py)) and SQLite ([sql/03_questions.sql](file:///d:/nightowl/sql/03_questions.sql)).

## 1. Complete Answer Table

| Question number | Business question | Answer | Unit | SQL query reference | Validation status |
|---:|---|---|---|---|---|
| 1 | Delivered orders after cleaning (all 16 weeks) | 316,981 | orders | `sql/03_questions.sql#Q1` | PASS (Python == SQL) |
| 2 | Net GMV by city since launch (ranked) | 1. Bengaluru: ₹32,123,771.74; 2. Mumbai: ₹29,164,027.49; 3. Gurugram: ₹17,017,372.66; 4. Hyderabad: ₹16,815,852.52 | INR | `sql/03_questions.sql#Q2` | PASS (Python == SQL) |
| 3 | Night order share since launch | 16.89% | % | `sql/03_questions.sql#Q3` | PASS (Python == SQL) |
| 4 | Average order value (GMV) since launch (Night / Day) | Night: ₹475.08 \| Day: ₹575.30 | INR / order | `sql/03_questions.sql#Q4` | PASS (Python == SQL) |
| 5 | On-time delivery % since launch (Night / Day) | Night: 80.31% \| Day: 66.58% | % | `sql/03_questions.sql#Q5` | PASS (Python == SQL) |
| 6 | Contribution margin per order since launch (Night / Day) | Night: -₹25.62 \| Day: ₹94.88 | INR / order | `sql/03_questions.sql#Q6` | PASS (Python == SQL) |
| 7 | City with most negative CM per night order | Hyderabad (-₹56.49) | INR / night order | `sql/03_questions.sql#Q7` | PASS (Python == SQL) |
| 8 | Night repeat rate (2+ night orders / 1+ night orders) | 85.72% (7,687 / 8,968) | % | `sql/03_questions.sql#Q8` | PASS (Python == SQL) |
| 9 | Refund rate since launch (Night / Day) | Night: 2.72% \| Day: 1.81% | % | `sql/03_questions.sql#Q9` | PASS (Python == SQL) |
| 10 | Duplicate order rows removed | 3,702 | rows | `sql/03_questions.sql#Q10` | PASS (Python == SQL) |
| 11 | Raw rows stamped in UTC | 102,224 | rows | `sql/03_questions.sql#Q11` | PASS (Python == SQL) |
| 12 | Experiment night orders per assigned user & % lift | Free delivery: 0.7467 \| Control: 0.6501 \| Lift: +14.85% | orders / user, % | `sql/03_questions.sql#Q12` | PASS (Python == SQL) |

---

## 2. Explicit Numerator & Denominator Definitions (AOV & Refund Rate)

- **Q4 AOV (Night & Day)**:
  - **Numerator**: Sum of gross `gmv` on cleaned `DELIVERED` orders since launch (`Night`: `₹13,940,154.26`; `Day`: `₹83,063,651.18`).
  - **Denominator**: Count of cleaned `DELIVERED` orders since launch (`Night`: `29,343`; `Day`: `144,383`).
- **Q9 Refund Rate (Night & Day)**:
  - **Numerator**: Sum of `ABS(refund_gmv)` from linked `REFUNDED` (`-R`) transactions, attributed using the **parent delivered order's** IST timestamp and city (`Night`: `₹378,998.28`; `Day`: `₹1,503,782.75`).
  - **Denominator**: Sum of gross `gmv` on cleaned `DELIVERED` orders since launch (`Night`: `₹13,940,154.26`; `Day`: `₹83,063,651.18`).

---

## 3. Query-by-Query Documentation (`sql/03_questions.sql`)

### Q1 — Delivered Orders (All 16 Weeks)
1. **What it does**: Counts cleaned `DELIVERED` orders across the full 16-week period.
2. **Why required**: Establishes the core analytical order denominator after deduplication and test exclusion.
3. **Input columns**: `orders_delivered.order_id`.
4. **Calculation steps**: `COUNT(*)` over `orders_delivered`.
5. **Output**: `316,981` orders.
6. **Validation method**: Reconciles with `cleaning_audit` and Python `len(orders_delivered)`.
7. **Edge cases**: Excludes `REFUNDED` (`-R`) and `CANCELLED` rows so refund rows are never double-counted as orders.

### Q2 — Net GMV by City Since Launch (Ranked)
1. **What it does**: Computes gross GMV, linked refund GMV, and net GMV per city since launch, ranked descending.
2. **Why required**: Measures post-launch city market size net of product refunds.
3. **Input columns**: `order_financials_allocated.{city, gmv, refund_gmv, net_gmv, is_since_launch}`.
4. **Calculation steps**: Filter `is_since_launch = 1`, `GROUP BY city`, `SUM(net_gmv)`, `RANK() OVER (ORDER BY SUM(net_gmv) DESC)`.
5. **Output**: Bengaluru (`₹32,123,771.74`), Mumbai (`₹29,164,027.49`), Gurugram (`₹17,017,372.66`), Hyderabad (`₹16,815,852.52`).
6. **Validation method**: Python groupby sum and independent Bengaluru GMV + refund check.
7. **Edge cases**: Uses parent order's `is_since_launch` and `city` for refund attribution.

### Q3 — Night Order Share Since Launch (%)
1. **What it does**: Computes percentage of since-launch delivered orders placed between `00:00` and `03:59` IST.
2. **Why required**: Quantifies Night Owl demand adoption relative to total post-launch volume.
3. **Input columns**: `orders_delivered.{is_night, is_since_launch}`.
4. **Calculation steps**: `100.0 * SUM(is_night) / COUNT(*)` where `is_since_launch = 1`.
5. **Output**: `16.89%` (`29,343 / 173,726`).
6. **Validation method**: Parity between SQL and Python `.mean() * 100`.
7. **Edge cases**: Requires prior UTC-to-IST normalization for `legacy_pos` orders.

### Q4 — Average Order Value (Night vs. Day Since Launch)
1. **What it does**: Computes mean gross GMV per delivered order for Night and Day since launch.
2. **Why required**: Explains unit-revenue differences between night and day baskets.
3. **Input columns**: `orders_delivered.{is_night, is_since_launch, gmv}`.
4. **Calculation steps**: Filter `is_since_launch = 1`, `GROUP BY is_night`, `AVG(gmv)`.
5. **Output**: Night `₹475.08`, Day `₹575.30`.
6. **Validation method**: Parity between SQL `AVG(gmv)` and Python `.mean()`.
7. **Edge cases**: Uses gross delivered GMV (not net of refunds or discounts), per specification.

### Q5 — On-Time Delivery % (Night vs. Day Since Launch)
1. **What it does**: Computes share of delivered orders arriving within `promised_minutes`.
2. **Why required**: Evaluates SLA performance in night vs. day operations.
3. **Input columns**: `orders_delivered.{is_night, is_since_launch, is_on_time}` (`delivered_minutes <= promised_minutes`).
4. **Calculation steps**: Filter `is_since_launch = 1`, `GROUP BY is_night`, `100.0 * SUM(is_on_time) / COUNT(*)`.
5. **Output**: Night `80.31%` (`23,566 / 29,343`), Day `66.58%` (`96,136 / 144,383`).
6. **Validation method**: Parity between SQL and Python; verified 0 null `delivered_minutes` in `orders_delivered`.
7. **Edge cases**: `CANCELLED` rows have null `delivered_minutes` and are excluded.

### Q6 — Contribution Margin per Order (Night vs. Day Since Launch)
1. **What it does**: Computes full contribution margin per delivered order after discounts, refunds, rider cost, packaging, and all 912 store-nights (`₹2,097,600`).
2. **Why required**: Answers core unit-economics profitability of Night Owl vs. core daytime business.
3. **Input columns**: `order_financials_allocated.{is_night, is_since_launch, variable_contribution}`, `store_night_calendar.store_night_cost`.
4. **Calculation steps**: `(SUM(variable_contribution) - total_night_store_cost) / COUNT(*)` for Night; `SUM(variable_contribution) / COUNT(*)` for Day.
5. **Output**: Night `-₹25.62/order`, Day `+₹94.88/order`.
6. **Validation method**: Parity between SQL, Python engine, and independent aggregate second-method test.
7. **Edge cases**: Explicitly retains all 16 zero-order store-nights (`₹36,800`) in Night fixed cost.

### Q7 — City with Most Negative CM per Night Order
1. **What it does**: Ranks cities by `net_contribution / night_orders` ascending and returns the worst city.
2. **Why required**: Identifies which city destroys the most margin per night order.
3. **Input columns**: `city_night_profitability.{city, night_orders, net_contribution, cm_per_order}`.
4. **Calculation steps**: `ORDER BY cm_per_order ASC LIMIT 1` (each city absorbs 228 store-nights = `₹524,400`).
5. **Output**: `Hyderabad` (`-₹56.49/order`; Gurugram is close second at `-₹55.24/order`).
6. **Validation method**: SQL vs Python exact match and city-sum reconciliation.
7. **Edge cases**: Per-order metric (`Hyderabad`) differs from total-rupee loss ranking (`Gurugram` `-₹289,421.90` vs `Hyderabad` `-₹285,900.42`).

### Q8 — Night Repeat Rate
1. **What it does**: Calculates the percentage of night customers since launch who placed 2 or more delivered night orders.
2. **Why required**: Measures customer stickiness and habit formation for Night Owl.
3. **Input columns**: `orders_delivered.{customer_id, is_since_launch, is_night}`.
4. **Calculation steps**: Aggregate `COUNT(*)` per `customer_id` where `is_since_launch = 1 AND is_night = 1`; divide customers with `count >= 2` by total customers with `count >= 1`.
5. **Output**: `85.72%` (`7,687 / 8,968` customers).
6. **Validation method**: SQL vs Python parity.
7. **Edge cases**: Only delivered orders count; test user `C_TEST_QA` excluded.

### Q9 — Refund Rate (Night vs. Day Since Launch)
1. **What it does**: Computes `ABS(refunded_gmv) / gross_gmv` (%) for Night and Day orders since launch.
2. **Why required**: Compares quality/fulfillment refund leakage between night and day.
3. **Input columns**: `order_financials_allocated.{is_night, is_since_launch, gmv, refund_gmv}`.
4. **Calculation steps**: `100.0 * SUM(ABS(refund_gmv)) / SUM(gmv)` grouped by `is_night` where `is_since_launch = 1`.
5. **Output**: Night `2.72%` (`₹378,998.28 / ₹13,940,154.26`), Day `1.81%` (`₹1,503,782.75 / ₹83,063,651.18`).
6. **Validation method**: SQL vs Python parity; verified refunds use parent order's timestamp and city.
7. **Edge cases**: 36 refund events occurred on `2026-11-23` early morning; attributing by parent order ensures they map to `2026-11-22`.

### Q10 — Duplicate Order Rows Removed
1. **What it does**: Returns the exact count of duplicate `order_id` rows removed in Phase 1.
2. **Why required**: Audits raw data hygiene.
3. **Input columns**: `cleaning_audit.{step, rows_affected}`.
4. **Calculation steps**: `SELECT rows_affected FROM cleaning_audit WHERE step = 'deduplicate_orders'`.
5. **Output**: `3,702` rows.
6. **Validation method**: Matches `DATASET_PROFILE.md` and Phase 1 validation.
7. **Edge cases**: Preserves `-R` refund rows as separate transactions from parent orders.

### Q11 — Raw Rows Stamped in UTC
1. **What it does**: Returns the count of raw `orders.csv` rows stamped in UTC (`source_system = 'legacy_pos'`).
2. **Why required**: Audits timezone remediation scope.
3. **Input columns**: `cleaning_audit.{step, rows_affected}`.
4. **Calculation steps**: `SELECT rows_affected FROM cleaning_audit WHERE step = 'normalize_timestamps'`.
5. **Output**: `102,224` rows.
6. **Validation method**: Matches `DATASET_PROFILE.md` and Phase 1 validation (`102,224` `Z`-suffixed `legacy_pos` rows).
7. **Edge cases**: Includes raw duplicates prior to deduplication, matching the question's "raw rows" wording.

### Q12 — Experiment Night Orders per Assigned User & % Lift
1. **What it does**: Computes mean delivered night orders since launch across all assigned users in `free_delivery` vs `control`, plus relative % lift.
2. **Why required**: Measures headline intent-to-treat demand lift of the free-delivery promotion.
3. **Input columns**: `experiment_assignment.{customer_id, experiment_group}`, `orders_delivered.{customer_id, is_since_launch, is_night}`.
4. **Calculation steps**: `LEFT JOIN` `orders_delivered` onto all `42,000` assigned users; compute `SUM(night_orders) / COUNT(*)` per arm and `100.0 * (free_delivery - control) / control`.
5. **Output**: `free_delivery`: `0.7467` (`15,754 / 21,098`); `control`: `0.6501` (`13,589 / 20,902`); Lift: `+14.85%`.
6. **Validation method**: Reconciles with `user_experiment_metrics.csv` (`42,000` rows) and SQL query `Q12`.
7. **Edge cases**: Retains zero-order users in the denominator (`LEFT JOIN`, never `INNER JOIN`).
