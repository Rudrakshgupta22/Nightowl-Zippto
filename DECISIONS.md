# Zippto Night Owl — Architectural & Modelling Decisions

## Phase 1: Data Cleaning & Hygiene
1. **Timezone Normalization (`normalize_timestamps`)**: Convert `source_system = 'legacy_pos'` timestamps from UTC (`Z`) to naive `Asia/Kolkata` (`+05:30`), and parse `source_system = 'app'` timestamps directly as naive IST before deriving date, hour, night/day, or launch flags.
2. **City Standardization (`standardize_cities`)**: Strip whitespace, lowercase, and map all 13 raw variants to the 4 canonical cities (`Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`); raise `ValueError` on any unmapped value.
3. **Deduplication Strategy (`deduplicate_orders`)**: Deduplicate on `order_id` (`keep='first'` after normalizing timestamps and cities). All 3,702 duplicate pairs match identically on business columns once normalized, and `-R` refund IDs remain distinct transactions.
4. **Test Order Exclusion (`exclude_test_orders`)**: Filter out `is_test = True` (900 distinct QA orders under `C_TEST_QA`).
5. **Status Separation & Parent Refund Attribution (`split_order_statuses`)**: Retain only `DELIVERED` orders (`316,981`) in `orders_delivered`; preserve `REFUNDED` rows (`10,005`) in `refund_transactions` linked via `parent_order_id` (`order_id` minus `-R`) and attributed to the **parent order's** `city` and `created_at_ist`; preserve `CANCELLED` rows (`8,661`) separately.
6. **Night Window Boundary (`00:00–04:00` IST)**: Classify `order_hour_ist IN (0, 1, 2, 3)` as Night (`[00:00, 04:00)` IST), matching the ₹58 night rider tier in `cost_rider_by_hour.csv` (verified 0 orders sit at exact `04:00:00`).

## Phase 2: Unit Economics & Store-Night Costs
7. **Refund Margin Reversal**: After validating that 100% of `refund_transactions` have `gmv < 0`, `discount == 0.0`, and `delivery_fee == 0.0`, reverse only the 22% goods margin (`0.22 * refund_gmv`) rather than subtracting 100% of refunded GMV from Zippto's commission.
8. **57-Day Store-Night Calendar (`912` Records)**: Build the complete `16 night stores × 57 days` (`2026-09-28` through `2026-11-23`) spine, matching the dataset's max IST timestamp (`2026-11-23 05:03:47` from refund events). Retain the 16 zero-order store-nights on `2026-11-23` (`₹36,800`) in full at store, city, company, and hour-band reconciliations (and document the 56-day sensitivity `-₹24.36` vs. `-₹25.62/order`).
9. **Break-Even Guard**: Compute `2300 / var_cm_per_order` only when `var_cm_per_order > 0`; mark break-even mathematically impossible (`breakeven_feasible = False`) when `<= 0` (including zero-order store-nights).
10. **SQLite vs. DuckDB Split**: Use standard-library `sqlite3` for batch SQL verification (`01_clean.sql`, `02_margin.sql`, `03_questions.sql`) and `duckdb` inside `app.py` for interactive `City → Store → Orders` drill-down.

## Phase 3: Experiment Inference
11. **Intent-to-Treat Denominator**: Keep all `42,000` assigned customers (`21,098` `free_delivery`, `20,902` `control`) in frequency, conversion, spend, and variable-margin denominators (`user_experiment_metrics.csv`).
12. **User-Level & Cluster-Ratio Bootstrap**: Use 5,000 user-level bootstrap replicates (fixed seed `20260928`) for skewed zero-inflated metrics and cluster-ratio bootstrap (`sum(gmv) / sum(orders)` resampling users) for Night AOV.
13. **Fixed Store Cost Exclusion from Arm Causal Diff**: Treat `₹2,097,600` store-night cost as shared capacity cost across the service rather than a marginal causal cost of the fee waiver, while transparently reporting both variable CM and pro-rata allocated net CM.
14. **Proposed MOV Thresholds as Hypotheses**: Any future pricing experiment thresholds in `CFO_MEMO.pdf` (`>= ₹650–₹700` MOV) are explicitly labeled as untested hypotheses.

## Phase 4: Dashboard Engineering
15. **Filter Invariance & Zero-Order Preservation**: Sidebar filters preserve zero-order store-nights in city/week aggregates and preserve zero-order assigned users in Experiment Lab denominators, while explicitly flagging single-arm fixed-cost non-applicability.
