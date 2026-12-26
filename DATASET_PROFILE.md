# Zippto Night Owl — Initial Dataset Profile

Prepared from the supplied dataset files on 26 December 2026. This is a profiling note, not the final analytical answer key.

## 1. Files and schemas

### `orders.csv`
- 340,249 raw rows; 15 columns.
- Columns: `order_id`, `customer_id`, `store_id`, `rider_id`, `city`, `created_at`, `source_system`, `status`, `gmv`, `discount`, `delivery_fee`, `promo_code`, `promised_minutes`, `delivered_minutes`, `is_test`.
- `promo_code` is nullable (280,899 nulls); `delivered_minutes` is nullable (18,921 nulls, associated with non-delivered records; verify before relying on this).
- Raw status counts: 321,328 `DELIVERED`; 10,128 `REFUNDED`; 8,793 `CANCELLED`.
- Raw `is_test=True`: 917 rows.
- Raw full-row duplicate count (all columns): 1,133 extra rows.
- Duplicate `order_id` rows: 3,702 extra rows (3,702 duplicated IDs, each appearing exactly twice). After timestamp normalization and city standardization, all duplicate pairs match on the other order attributes. Some are not full-row identical because source/timestamp and/or city spelling differ.
- `REFUNDED` rows have negative `gmv`; their `order_id` has a `-R` suffix and links to the original order after removing that suffix. Raw refund rows: 10,128; after de-duplicating refund transaction IDs: 10,005. All refund base IDs link to delivered orders.

### Dimension and experiment files
- `customers.csv`: 42,000 rows; `customer_id`, `city`, `signup_date`.
- `experiment_assignment.csv`: 42,000 rows; `customer_id`, `experiment_group`, `assigned_at`. No duplicate customer assignments. Counts: 21,098 `free_delivery`, 20,902 `control`.
- `stores.csv`: 28 rows; `store_id`, `city`, `night_enabled`. 16 stores are night-enabled (4 per city), 12 are not.
- `riders.csv`: 240 rows; `rider_id`, `city`.
- All non-test order customer IDs match `customers.csv`; all order store IDs and rider IDs match their respective dimensions. Test rows use `customer_id=C_TEST_QA`, which is expected to be excluded.

### Cost files
- `cost_rider_by_hour.csv`: 24 rows; `hour`, `rider_cost_per_order`.
- Rider cost schedule: hours 00–03 = ₹58; 04–05 = ₹42; 06–21 = ₹34; 22–23 = ₹42.
- `cost_sheet.json`: `gross_margin_on_goods=0.22`; `packaging_cost_per_order=₹7`; `night_store_cost_per_store_per_night=₹2,300`.
- Cost-sheet note: net revenue = 22% of (GMV - discount) + delivery fee. Night store cost applies to night-enabled stores for every night (00:00–04:00 IST) since launch.

## 2. Timezone findings

- `source_system=legacy_pos`: all 102,224 raw rows have a trailing `Z` in `created_at`, so these timestamps are UTC.
- `source_system=app`: all 238,025 raw timestamps are timezone-naive and are treated as IST, consistent with the dataset description.
- Convert `legacy_pos` timestamps from UTC to `Asia/Kolkata`; do not shift `app` timestamps.
- After this conversion, duplicate `order_id` pairs have matching local timestamps.
- IST data coverage observed: 2026-08-03 06:00:31 through 2026-11-23 05:03:47.
- Launch cutoff: 2026-09-28 00:00:00 IST. Apply this cutoff only after timestamp normalization.

## 3. City standardization

Trim leading/trailing spaces first, then map all observed city variants:
- Bengaluru: `Bengaluru`, `bengaluru`, `Bangalore`, `BLR`
- Mumbai: `Mumbai`, `mumbai`, `Bombay`
- Gurugram: `Gurugram`, `gurugram`, `Gurgaon`
- Hyderabad: `Hyderabad`, `hyderabad`, `Hyd`

All observed city spellings map to one of the four canonical cities after trimming whitespace.

## 4. Initial cleaning-count cross-check

A first-pass order-ID de-duplication followed by test-order exclusion gives:

| Stage | Rows |
|---|---:|
| Raw order rows | 340,249 |
| Duplicate rows removed by `order_id` | 3,702 |
| Rows after de-duplication | 336,547 |
| Distinct test orders removed | 900 |
| Rows after test-order exclusion | 335,647 |
| Delivered rows remaining | 316,981 |

Duplicate rows removed by status: 3,477 delivered, 123 refunded, 102 cancelled. Distinct test orders after de-duplication: 870 delivered and 30 cancelled.

These counts are an independent cross-check. The implementation should reproduce them and include a row-count audit by stage.

## 5. Experiment split sanity check

- Assignment table contains 42,000 customers and no repeated `customer_id`.
- Free-delivery: 21,098; control: 20,902.
- A simple 50/50 count-balance chi-square test gives p ≈ 0.339. This is only a split-size check, not a complete randomisation validation. M4 must also compare pre-launch behaviour, city mix and other relevant baseline characteristics.
- Include assigned users with zero orders when calculating per-assigned-user outcomes.

## 6. Critical modelling rules for implementation

1. Keep raw files unchanged. Write cleaned/staged outputs separately.
2. De-duplicate transaction rows using `order_id`, including `-R` refund transaction IDs. Do not treat an original order and its `-R` refund row as duplicates.
3. Normalize timezone before deriving local date, hour, night/day, week or launch eligibility.
4. Standardize city strings after trimming spaces.
5. Exclude `is_test=True` records using the explicit flag.
6. Keep only delivered orders for order-count, AOV, on-time and customer-order analyses. Keep refunds as a separate negative transaction table and link them to the parent order by stripping `-R`.
7. Attribute refunds to the parent order's city and IST order time for night/day and since-launch analysis; do not classify a refund by its refund-event timestamp.
8. For net GMV, combine delivered-order GMV with the linked negative refund GMV.
9. For contribution margin, use the cost-sheet net revenue rule (22% of goods revenue after discount, plus delivery fee), and ensure refund impact is handled consistently and documented. Rider and packaging costs are incurred on delivered orders. Do not charge rider/packaging costs to refund rows.
10. Build an explicit calendar of every night-enabled store × every night since launch in the available period. Store-night cost is ₹2,300 even when that store-night has zero orders. Do not allocate fixed cost only across store-nights that had orders.
11. There are 16 night-enabled stores. From 2026-09-28 through 2026-11-23 inclusive, the full calendar has 57 dates per enabled store (912 potential store-nights), subject to clearly documenting the dataset-end convention.
12. The experiment's denominator is all assigned users in each arm, not only users who ordered. Compute user-level outcomes and bootstrap users, not individual orders.
13. Report partial final weeks transparently if the dataset-end date does not provide a complete seven-day experiment week.

## 7. Required files from the build agent

- Reproducible cleaning pipeline and row-level audit.
- SQL for each of the 12 questions and an answer table.
- Unit economics model with explicit fixed-cost treatment.
- Experiment analysis, baseline balance, effect sizes, confidence intervals and weekly novelty chart.
- Interactive dashboard with city, hour-band, week and experiment filters and city → store → order drill-down.
- One-page CFO memo and honest AI usage/verification log.
- README, data dictionary, architecture, methodology, testing and walkthrough documentation.

Do not treat this profile as permission to hard-code outputs. Re-read the source files in the project and reproduce every count in code.
