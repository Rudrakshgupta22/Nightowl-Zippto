# Zippto Night Owl — 20-Minute Technical Walkthrough Guide

## Minute 0–3: Problem Framing & Raw Data Audit (`src/cleaning.py`, `sql/01_clean.sql`)
1. Open [DATASET_PROFILE.md](file:///d:/nightowl/DATASET_PROFILE.md) and [report/DATA_QUALITY_REPORT.md](file:///d:/nightowl/report/DATA_QUALITY_REPORT.md).
2. Walk through the 5 hygiene traps caught in `src/cleaning.py`:
   - **Mixed Timezones**: `102,224` `legacy_pos` UTC (`Z`) timestamps vs. `238,025` `app` naive IST timestamps normalized via `normalize_timestamps()`.
   - **City Variants**: 13 spellings/whitespace forms (`'bengaluru '`, `'BLR'`, `'Bombay'`, `'Gurgaon'`, `'Hyd'`) mapped cleanly to 4 cities.
   - **Duplicates**: `3,702` duplicate `order_id`s removed *after* timezone & city normalization (`340,249 → 336,547`).
   - **Test Orders**: `900` distinct QA orders (`917` raw rows, `C_TEST_QA`) removed (`→ 335,647`).
   - **Status Separation & Refunds**: `316,981` `DELIVERED` orders retained; `10,005` `-R` `REFUNDED` rows linked 100% to parent delivered orders and attributed to parent `city` and `created_at_ist`.
3. Show parity verification in [src/validation.py](file:///d:/nightowl/src/validation.py) (9/9 checks) and [tests/test_cleaning.py](file:///d:/nightowl/tests/test_cleaning.py).

## Minute 3–8: Unit Economics & Zero-Order Store-Night Accounting (`src/finance.py`, `sql/02_margin.sql`)
1. Walk through `build_order_financials()`:
   - Show refund validation (`discount=0`, `delivery_fee=0`, `gmv<0`) justifying the `22%` goods-margin reversal (`0.22 * (gmv - discount + refund_gmv) + delivery_fee - rider_cost - 7`).
2. Highlight `build_store_night_calendar()`:
   - Cross-join of `16` night-enabled stores × `57` days (`2026-09-28` to `2026-11-23`) = **912 store-nights** (`₹2,097,600`).
   - Explain why `2026-11-23` has **16 zero-order store-nights (`₹36,800`)** and how `summarize_profitability()` retains them at store, city, company, and hour-band levels without silent omission.
3. Review the 12-question answer table in [report/ANSWERS.md](file:///d:/nightowl/report/ANSWERS.md) and second-method verifications in [report/ANSWER_VALIDATION.md](file:///d:/nightowl/report/ANSWER_VALIDATION.md).

## Minute 8–13: Free Delivery Experiment Readout (`analysis/experiment.py`)
1. Open [report/EXPERIMENT_ANALYSIS.md](file:///d:/nightowl/report/EXPERIMENT_ANALYSIS.md) and [report/EXPERIMENT_METHODOLOGY.md](file:///d:/nightowl/report/EXPERIMENT_METHODOLOGY.md).
2. Walk through:
   - **Randomisation**: `50.23%` vs. `49.77%` (`p = 0.339`), balanced city mix (`p = 0.493`), and why we checked pre-launch covariates (`pre_launch_active_rate` `+1.05 pp`, `SMD = +0.031`) with HC1 OLS adjustment.
   - **Conversion vs. Frequency vs. AOV**: Conversion (`+0.35 pp`, `p = 0.377`) and cluster-bootstrapped AOV (`+₹0.99`, `p = 0.700`) are **not significant**, while frequency jumped `+14.85%` (`p = 0.0002`).
   - **Margin & Novelty**: Night variable CM/user fell **-33.13%** (`-₹12.73/user`, `p = 0.0002`), and weekly lift decayed from **+36.57%** (Week 1) to **-0.03%** (Week 8, `p = 0.0022`).
   - **Cannibalisation**: No daytime cannibalisation (`+0.95%`, `p = 0.265` unadjusted; `p = 0.112` adjusted).

## Minute 13–17: Live Dashboard Tour (`app.py`)
1. Run `streamlit run app.py` (or open deployed URL).
2. Demonstrate sidebar global filters (`City`, `Hour Band`, `Week Preset`, `Experiment Group`).
3. Show the **Unit Economics** waterfall (including `Zero-Order Store-Nights`), **City Intelligence** DuckDB-backed `City → Store → Orders` drill-down, and **Experiment Lab** significant vs. inconclusive callouts.

## Minute 17–20: Executive Recommendation & AI Judgment (`CFO_MEMO.pdf`, `AI_USAGE_LOG.md`)
1. Present the 1-page [report/CFO_MEMO.pdf](file:///d:/nightowl/report/CFO_MEMO.pdf): stop blanket free delivery, pause Hyderabad & Gurugram night ops, test MOV-gated delivery in Bengaluru & Mumbai, and state the quantitative reversal threshold (`>= ₹55` var CM/order, `>= 50` orders/store-night for 4+ weeks).
2. Review [report/AI_USAGE_LOG.md](file:///d:/nightowl/report/AI_USAGE_LOG.md) and run `python -m unittest discover -s tests -v` (`26/26` passing).
