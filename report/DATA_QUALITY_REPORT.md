# Zippto Night Owl — Data Quality Report (Phase 1)

## 1. Executive Summary

We inspected all raw source files in the Zippto Night Owl v1.1 dataset (`orders.csv`, `customers.csv`, `stores.csv`, `riders.csv`, `experiment_assignment.csv`, `cost_rider_by_hour.csv`, `cost_sheet.json`) and built a reproducible cleaning pipeline (`src/cleaning.py` and `sql/01_clean.sql`). All raw files remain unmodified.

Every independently profiled checkpoint was reproduced from first principles:
- **340,249** raw order rows
- **102,224** `legacy_pos` UTC timestamps normalized to IST (`+05:30`)
- **238,025** `app` naive IST timestamps parsed directly
- **102,359** rows with non-canonical city spellings or whitespace standardized
- **3,702** duplicate `order_id` rows removed (`3,477` DELIVERED, `123` REFUNDED, `102` CANCELLED)
- **917** raw test rows (`900` distinct test orders: `870` DELIVERED, `30` CANCELLED) excluded
- **10,005** deduplicated `REFUNDED` rows (`10,128` raw) preserved in a separate negative transaction table and 100% linked to delivered parent orders
- **316,981** cleaned `DELIVERED` orders retained for analytical use

---

## 2. Stage-by-Stage Row Count Audit

| Stage | Rows Before | Rows After | Rows Affected | Notes |
|---|---:|---:|---:|---|
| Raw `orders.csv` | 340,249 | 340,249 | — | 321,328 DELIVERED; 10,128 REFUNDED; 8,793 CANCELLED |
| `normalize_timestamps` | 340,249 | 340,249 | 102,224 | Converted `legacy_pos` UTC (`Z`) to `Asia/Kolkata`; kept `app` IST |
| `standardize_cities` | 340,249 | 340,249 | 102,359 | Trimmed whitespace and mapped 13 raw variants to 4 canonical cities |
| `deduplicate_orders` | 340,249 | 336,547 | 3,702 | Removed 3,702 duplicate `order_id` rows (1,133 full-row + 2,569 cross-format) |
| `exclude_test_orders` | 336,547 | 335,647 | 900 | Removed `is_test = True` (`customer_id = C_TEST_QA`) |
| `retain_delivered_orders` | 335,647 | 316,981 | 18,666 excluded | Retained 316,981 `DELIVERED` rows; separated 18,666 non-delivered rows (10,005 `REFUNDED` + 8,661 `CANCELLED`) |
| `extract_refund_transactions` | 335,647 | 10,005 | 10,005 | Separate `refund_transactions` table (`-R` linked to parent) |
| `extract_cancelled_orders` | 335,647 | 8,661 | 8,661 | Separate `orders_cancelled` table (excluded from order/GMV KPIs) |

---

## 3. Data Quality Findings & Remediation

### 3.1 Mixed Timezones (`source_system`)
- `legacy_pos` (102,224 rows): All timestamps end in `Z` (UTC). Converted to naive IST (`Asia/Kolkata`, `+05:30`).
- `app` (238,025 rows): All timestamps are timezone-naive IST (`YYYY-MM-DD HH:MM:SS`).
- **Coverage after normalization**: `2026-08-03 06:00:31` IST through `2026-11-23 05:03:47` IST.
- **Launch cutoff**: `2026-09-28 00:00:00` IST applied only after normalization.

### 3.2 City Spelling & Whitespace Variants
Observed 13 raw city strings across `orders.csv`, including trailing whitespace (`'bengaluru '`, `'hyderabad '`), lowercase (`'mumbai'`, `'gurugram'`), and aliases (`'Bangalore'`, `'BLR'`, `'Bombay'`, `'Gurgaon'`, `'Hyd'`). All 340,249 rows mapped cleanly to `Bengaluru`, `Mumbai`, `Gurugram`, or `Hyderabad` with 0 unmapped values.

### 3.3 Duplicate `order_id` Records
- 3,702 `order_id` values appeared exactly twice (7,404 total rows; max occurrences = 2).
- 1,133 were exact full-row duplicates; 2,569 differed only in raw `source_system`/`created_at` formatting or raw `city` spelling.
- After timestamp normalization and city standardization, all 3,702 pairs matched identically on all business attributes (`customer_id`, `store_id`, `rider_id`, `city`, `created_at_ist`, `status`, `gmv`, `discount`, `delivery_fee`, `promo_code`, `promised_minutes`, `delivered_minutes`, `is_test`).

### 3.4 Test / QA Orders
- `is_test = True` flagged 917 raw rows (900 distinct orders after deduplication: 870 `DELIVERED`, 30 `CANCELLED`, 0 `REFUNDED`).
- All 900 distinct test orders used `customer_id = C_TEST_QA`. None remain in any analytical table.

### 3.5 Refund Transactions (`-R`)
- 10,005 unique `REFUNDED` rows after deduplication (all `order_id`s end with `-R`; all `gmv < 0`, range `-3,166.67` to `-24.55`; `discount = 0.0`, `delivery_fee = 0.0`).
- 100% (10,005 / 10,005) link to a `DELIVERED` parent order by stripping `-R`, with 1:1 cardinality (`parent_order_id` is unique).
- 66 are full refunds (`abs(refund.gmv) == parent.gmv`) and 9,939 are partial refunds.
- All 10,005 refund rows have `refund_created_at_ist > parent_created_at_ist`. Per modelling rules, refunds are attributed to the parent order's `city` and `created_at_ist` for night/day and since-launch segmentation.

### 3.6 Dimension & Referential Integrity
- `customers.csv`: 42,000 unique customers, 0 duplicates, 4 canonical cities.
- `experiment_assignment.csv`: 42,000 unique customers (`21,098` `free_delivery`, `20,902` `control`), exact 1:1 match with `customers.csv`.
- `stores.csv`: 28 unique stores (16 `night_enabled = True`, 4 per city; 12 `night_enabled = False`).
- `riders.csv`: 240 unique riders, 0 duplicates, 4 canonical cities.
- For all 335,647 non-test orders: 0 missing `customer_id`, 0 missing `store_id`, 0 missing `rider_id`, and 0 city mismatches between standardized order `city` and `stores.city`.
- `delivered_minutes` is non-null for all 316,981 `DELIVERED` orders (range `4.0` to `27.0` min; `promised_minutes` in `{10, 15}`) and null for all `CANCELLED` (8,661) and `REFUNDED` (10,005) rows.
