# Zippto Night Owl — Data Dictionary (Phase 1)

## 1. Raw Source Files (Unmodified)

### `orders.csv` (340,249 rows)
| Column | Type | Nullable | Description |
|---|---|---|---|
| `order_id` | string | No | Unique transaction ID (refunds carry `-R` suffix; raw has 3,702 duplicates) |
| `customer_id` | string | No | Customer identifier (`C_TEST_QA` for test orders) |
| `store_id` | string | No | Store identifier |
| `rider_id` | string | No | Rider identifier |
| `city` | string | No | Raw city name (contains whitespace and aliases) |
| `created_at` | string | No | Raw timestamp (`Z` UTC for `legacy_pos`, naive IST for `app`) |
| `source_system` | string | No | Originating system: `app` or `legacy_pos` |
| `status` | string | No | `DELIVERED`, `REFUNDED`, or `CANCELLED` |
| `gmv` | float64 | No | Gross Merchandise Value in INR (negative for `REFUNDED`) |
| `discount` | float64 | No | Discount applied in INR |
| `delivery_fee` | float64 | No | Delivery fee charged to customer in INR |
| `promo_code` | string | Yes | Promo code used (280,899 nulls in raw) |
| `promised_minutes` | int64 | No | Promised SLA in minutes (`10` or `15`) |
| `delivered_minutes` | float64 | Yes | Actual delivery duration in minutes (null for `CANCELLED` and `REFUNDED`) |
| `is_test` | bool | No | QA/test order flag (`True` for test rows) |

### Dimension & Cost Files
- **`customers.csv`** (42,000 rows): `customer_id` (PK), `city`, `signup_date`.
- **`stores.csv`** (28 rows): `store_id` (PK), `city`, `night_enabled` (`bool`).
- **`riders.csv`** (240 rows): `rider_id` (PK), `city`.
- **`experiment_assignment.csv`** (42,000 rows): `customer_id` (PK), `experiment_group` (`free_delivery` | `control`), `assigned_at`.
- **`cost_rider_by_hour.csv`** (24 rows): `hour` (0–23 IST), `rider_cost_per_order` (₹58 for 00–03, ₹42 for 04–05 & 22–23, ₹34 for 06–21).
- **`cost_sheet.json`**: `gross_margin_on_goods` (`0.22`), `packaging_cost_per_order` (`7.0`), `night_store_cost_per_store_per_night_inr` (`2300.0`).

---

## 2. Cleaned Analytical Tables (`data/cleaned/` & `sql/01_clean.sql`)

### `orders_delivered` (316,981 rows)
Deduplicated, non-test `DELIVERED` orders with normalized IST timestamps and standardized cities.
| Derived Column | Type | Description |
|---|---|---|
| `raw_city` | string | Original `city` string before standardization |
| `city` | string | Canonical city (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`) |
| `raw_created_at` | string | Original `created_at` string |
| `created_at_ist` | datetime | Normalized timestamp in IST (`Asia/Kolkata`, naive) |
| `order_date_ist` | date | Calendar date in IST |
| `order_hour_ist` | int | Hour of day in IST (0–23) |
| `is_night` | bool/int | `True`/`1` if `order_hour_ist` in `{0, 1, 2, 3}` (00:00–03:59 IST), else `False`/`0` |
| `is_since_launch` | bool/int | `True`/`1` if `created_at_ist >= '2026-09-28 00:00:00'`, else `False`/`0` |
| `is_on_time` | bool/int | `True`/`1` if `delivered_minutes <= promised_minutes`, else `False`/`0` |

### `refund_transactions` (10,005 rows)
Deduplicated, non-test `REFUNDED` rows with negative `gmv`, linked to `orders_delivered`.
| Derived Column | Type | Description |
|---|---|---|
| `parent_order_id` | string | `order_id` with trailing `-R` stripped; FK to `orders_delivered.order_id` |
| `refund_created_at_ist` | datetime | Normalized IST timestamp of the refund event |
| `parent_city` | string | Canonical city of the parent delivered order |
| `parent_created_at_ist` | datetime | IST timestamp of the parent delivered order |
| `parent_order_date_ist` | date | IST date of the parent delivered order |
| `parent_order_hour_ist` | int | IST hour of the parent delivered order |
| `parent_is_night` | bool/int | Whether the parent order was placed during night hours (00:00–03:59 IST) |
| `parent_is_since_launch` | bool/int | Whether the parent order was placed on or after `2026-09-28 00:00:00` IST |

### `orders_cancelled` (8,661 rows)
Deduplicated, non-test `CANCELLED` rows with IST time flags, kept separate for auditability.
