# Zippto Night Owl — Financial Methodology (Phase 2)

## 1. Monetary Assumptions & Refund Treatment

From [cost_sheet.json](file:///d:/nightowl/cost_sheet.json) and [cost_rider_by_hour.csv](file:///d:/nightowl/cost_rider_by_hour.csv):
- **Gross margin on goods**: `22%` (`0.22`)
- **Packaging cost**: `₹7.00` per delivered order
- **Night store operating cost**: `₹2,300.00` per night-enabled store per night
- **Rider cost by IST hour**:
  - `00:00–03:59`: `₹58.00`
  - `04:00–05:59` & `22:00–23:59`: `₹42.00`
  - `06:00–21:59`: `₹34.00`

### Refund Validation & Accounting Treatment
Before applying the margin reversal, `validate_refund_monetary_fields()` verifies across all `10,005` deduplicated rows in `refund_transactions.csv`:
- `gmv < 0` for 100% of rows (`-₹3,166.67` to `-₹24.55`, total `-₹3,374,553.45`).
- `discount == 0.0` and `delivery_fee == 0.0` for 100% of rows.

Because refunds represent returned/damaged goods value (`refund_gmv < 0`) rather than refunded delivery fees or discounts, each linked refund reverses only the **22% goods margin** (`0.22 × refund_gmv`), rather than subtracting 100% of `refund_gmv` from Zippto's 22% commission/margin:

```text
Net GMV                  = gmv + refund_gmv
Gross Goods Contribution = 0.22 × (gmv - discount)
Refund Goods Reversal    = 0.22 × refund_gmv   (negative)
Net Revenue              = Gross Goods Contribution + Refund Goods Reversal + delivery_fee
                         = 0.22 × (gmv - discount + refund_gmv) + delivery_fee
Variable Contribution    = Net Revenue - rider_cost - packaging_cost
```

Rider cost and packaging cost are incurred once on physical delivery (`DELIVERED` rows) and are never charged to `-R` refund rows.

---

## 2. Store-Night Calendar & Dataset-End Convention

- **Calendar**: Cross-join of the `16` night-enabled stores (`stores.night_enabled = True`) × `57` inclusive dates (`2026-09-28` through `2026-11-23`) = **912 store-nights** (`₹2,097,600.00`).
- **Dataset-end convention**: Delivered orders span `2026-08-03 06:00:31` through `2026-11-22 23:59:33` IST, while 36 refund events occur up to `2026-11-23 05:03:47` IST. Including `2026-11-23` yields `896` active store-nights (`₹2,060,800.00` allocated as `₹2,300 / night_orders`) and `16` zero-order store-nights (`₹36,800.00` retained in store, city, and company net contribution and shown explicitly in the hour-band reconciliation table).

---

## 3. Function-by-Function Documentation ([src/finance.py](file:///d:/nightowl/src/finance.py))

### `load_phase2_inputs(cleaned_dir, raw_dir)`
1. **What it does**: Loads cleaned CSVs (`orders_delivered.csv`, `refund_transactions.csv`, `cleaning_audit.csv`) and raw dimension/cost files (`customers.csv`, `stores.csv`, `riders.csv`, `experiment_assignment.csv`, `cost_rider_by_hour.csv`, `cost_sheet.json`).
2. **Why required**: Centralizes I/O with explicit schemas so raw source files are never mutated.
3. **Input columns**: Full schemas of cleaned and dimension files.
4. **Calculation steps**: Reads CSVs with explicit `dtype` and `parse_dates` and parses JSON.
5. **Output**: `Phase2Inputs` frozen dataclass.
6. **Validation method**: Exercised by `TestFinanceIntegration.setUpClass`.
7. **Edge cases**: Preserves string IDs (`order_id`, `store_id`) to prevent numeric coercion.

### `validate_refund_monetary_fields(refunds)`
1. **What it does**: Asserts `gmv < 0`, `discount == 0`, and `delivery_fee == 0` on every refund row.
2. **Why required**: Ensures the 22%-goods-margin reversal rule is valid on the actual data.
3. **Input columns**: `gmv`, `discount`, `delivery_fee`.
4. **Calculation steps**: Boolean mask checks raising `ValueError` on any violation.
5. **Output**: `None` (raises on invalid data).
6. **Validation method**: Tested on all 10,005 real refund rows.
7. **Edge cases**: Would catch future data changes where delivery fees are refunded.

### `build_order_financials(orders_delivered, refund_transactions, cost_rider_by_hour, cost_sheet)`
1. **What it does**: Enriches every delivered order with `refund_gmv`, `net_gmv`, `net_revenue`, `rider_cost`, `packaging_cost`, `variable_contribution`, and `hour_band`.
2. **Why required**: Establishes exact order-level unit economics before fixed store-night allocation.
3. **Input columns**: `order_id`, `order_hour_ist`, `gmv`, `discount`, `delivery_fee`, `refund_transactions.{parent_order_id, gmv}`, `cost_rider_by_hour`.
4. **Calculation steps**: Aggregates refunds by `parent_order_id`, left-joins onto delivered orders, computes net revenue, joins hourly rider cost, subtracts rider and packaging costs, assigns hour band.
5. **Output**: Order-level DataFrame (`316,981` rows).
6. **Validation method**: Sample order unit test (`test_sample_order_revenue_and_refund_reversal`) + aggregate second-method verification.
7. **Edge cases**: Orders with no refund receive `refund_gmv = 0.0`; missing hour rates raise `ValueError`.

### `build_store_night_calendar(order_financials, stores, cost_sheet, start_date, end_date)`
1. **What it does**: Builds the 912-row store-night calendar and allocates `₹2,300` per active store-night back onto night orders since launch.
2. **Why required**: Guarantees zero-order store-nights are never dropped from fixed-cost totals.
3. **Input columns**: `stores.{store_id, city, night_enabled}`, `order_financials.{store_id, order_date_ist, is_night, is_since_launch, ...}`.
4. **Calculation steps**: Cross-joins 16 night stores × 57 dates, left-joins since-launch night order aggregates, computes `allocated_cost_per_order = 2300 / night_orders` (0 when `night_orders == 0`), retains `unallocated_zero_order_cost = 2300` for zero-order nights, and merges allocation onto `order_financials`.
5. **Output**: `(store_night_calendar [912 rows], order_financials_allocated [316,981 rows])`.
6. **Validation method**: Unit test with synthetic zero-order nights + full 912-row / ₹2,097,600 reconciliation test.
7. **Edge cases**: Raises `ValueError` if any night order occurs at a non-night-enabled store.

### `compute_breakeven_orders(fixed_cost, var_cm_per_order)`
1. **What it does**: Computes `fixed_cost / var_cm_per_order` and guards against non-positive variable contribution.
2. **Why required**: Prevents division by zero or misleading negative break-even order counts.
3. **Input columns**: Scalar `fixed_cost` (`2300.0`) and `var_cm_per_order`.
4. **Calculation steps**: Returns `(None, False)` if `var_cm_per_order <= 0` or `NaN`; else `(fixed_cost / var_cm_per_order, True)`.
5. **Output**: `(Optional[float], bool)`.
6. **Validation method**: Unit tested for `0.0`, `-5.0`, and `50.0` in `test_zero_order_store_nights_retained_and_breakeven_guard`.
7. **Edge cases**: Correctly marks zero-order store-nights (`var_cm_per_order = 0`) as infeasible.

### `summarize_profitability(orders_alloc, calendar)`
1. **What it does**: Produces reconciled profitability tables for Night vs. Day, City Night, City Overall, Hour Band, and Store-Night Summary.
2. **Why required**: Ensures store, city, hour-band, and company totals reconcile identically.
3. **Input columns**: Enriched `orders_alloc` and `calendar`.
4. **Calculation steps**: Groups by segment/city/hour_band/store and appends an explicit `"Unallocated (Zero-order store-nights)"` row (`-₹36,800.00`) to `hour_band_profitability`.
5. **Output**: Dict of 5 reconciled summary DataFrames.
6. **Validation method**: `test_city_store_hour_weighted_reconciliations`.
7. **Edge cases**: Keeps pre-launch orders out of since-launch profitability summaries.

### `build_user_experiment_metrics(orders_alloc, experiment_assignment, customers)`
1. **What it does**: Creates `data/cleaned/user_experiment_metrics.csv` at `1` row per assigned customer (`42,000` rows).
2. **Why required**: Provides the exact intent-to-treat user-level denominator for Phase 3 statistical testing.
3. **Input columns**: `experiment_assignment`, `customers.city`, and since-launch `orders_alloc`.
4. **Calculation steps**: Left-joins since-launch user aggregates onto all 42,000 assigned users, filling zero-order users with `0` / `0.0`.
5. **Output**: DataFrame (`42,000` rows, 12 required columns).
6. **Validation method**: `test_user_experiment_metrics_denominator_and_reconciliation`.
7. **Edge cases**: Preserves all 42,000 assigned users regardless of order activity; only since-launch (`>= 2026-09-28`) orders are included since `assigned_at = 2026-09-28`.
