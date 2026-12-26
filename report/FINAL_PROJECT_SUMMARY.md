# Zippto Night Owl — Final Project Summary

**India AI Open Round 2 · Data Analyst (Build)**  
**Date:** 26 December 2026

---

## 1. Executive Summary

Across 16 weeks of Zippto operations (`2026-08-03` through `2026-11-23` IST), we audited and cleaned **340,249** raw order records into **316,981** verified delivered orders, modeled full unit economics across **912** post-launch store-nights, evaluated a **42,000-customer** randomised free-delivery experiment, and built a 7-page interactive Streamlit BI dashboard.

**Bottom Line:** Zippto Night Owl shows strong customer stickiness (**85.72%** repeat rate) and superior on-time delivery (**80.31%** vs. **66.58%** day), but loses **-₹25.62 per night order** (**-₹751,693** total loss) because average volume (**32.17** orders/store-night) trails the **50.14** break-even threshold. Blanket free delivery lifted order frequency (**+14.85%**) without attracting new users (`p = 0.377`) or lifting AOV (`p = 0.700`), reduced night variable margin per assigned user by **-33.13%** (**-₹12.73/user**), and faded to **-0.03%** lift by Week 8. We recommend discontinuing unconditional free delivery, pausing midnight store operations in Hyderabad and Gurugram (76.5% of night losses), and testing MOV-gated free delivery hypotheses in Bengaluru and Mumbai.

---

## 2. Phase-by-Phase Deliverables & Verification

### Phase 1 — Data Intelligence & Cleaning
- Reconciled all profiling checkpoints: `340,249` raw rows → `102,224` UTC (`legacy_pos`) normalized to IST → `102,359` city variants standardized → `3,702` duplicate `order_id` rows removed → `900` distinct test orders excluded (`917` raw rows) → `316,981` delivered orders, `10,005` linked `-R` refund transactions, and `8,661` cancelled orders separated.
- **Verification**: 9/9 checks pass in [src/validation.py](file:///d:/nightowl/src/validation.py); Python-vs-SQLite parity verified in [tests/test_cleaning.py](file:///d:/nightowl/tests/test_cleaning.py).

### Phase 2 — Unit Economics & 12 Business Questions
- All 12 business questions in [questions.md](file:///d:/nightowl/questions.md) answered and cross-validated between Python ([src/questions.py](file:///d:/nightowl/src/questions.py)) and SQLite ([sql/03_questions.sql](file:///d:/nightowl/sql/03_questions.sql)).
- Complete `16 stores × 57 days = 912` store-night calendar (`₹2,097,600` fixed cost, explicitly retaining `16` zero-order store-nights = `₹36,800` on `2026-11-23`).
- Reconciled across store, city, hour-band, and company totals, plus 3 independent second-method aggregate verifications in [tests/test_finance.py](file:///d:/nightowl/tests/test_finance.py).

### Phase 3 — Experiment Readout (M4)
- **Randomisation**: `21,098` `free_delivery` vs. `20,902` `control` (`p = 0.3389`), balanced cities (`p = 0.4925`), small pre-launch activity/tenure differences (`|SMD| <= 0.031`) verified via HC1 OLS sensitivity.
- **Outcomes (5,000 User-Level Bootstrap Replicates)**:
  - Night Conversion: `21.53%` vs. `21.18%` (`+0.35 pp`, `p = 0.3773`, NS)
  - Night Orders / User: `0.7467` vs. `0.6501` (`+14.85%`, `p = 0.0002`, Sig)
  - Night AOV (Cluster): `₹475.54` vs. `₹474.54` (`+₹0.99`, `p = 0.7003`, NS)
  - Night Variable CM / User: `₹25.71` vs. `₹38.44` (`-33.13%`, `p = 0.0002`, Sig)
  - Weekly Lift Trend (Weeks 1–8): `+36.57%` → `-0.03%` (`-4.26 pp/week`, `p = 0.0022`)
  - Day Orders / User (Cannibalisation): `3.4539` vs. `3.4213` (`+0.95%`, `p = 0.2651`, NS)

### Phase 4 — Interactive Dashboard & Phase 5 — Executive Memo & QA
- 7-page dark-theme Streamlit + Plotly + DuckDB dashboard ([app.py](file:///d:/nightowl/app.py)), tested across all pages and global filters via `AppTest` and local HTTP health probe (`200 ok`).
- 1-page CFO Decision Memo ([report/CFO_MEMO.pdf](file:///d:/nightowl/report/CFO_MEMO.pdf)) and honest AI Judgment Log ([report/AI_USAGE_LOG.md](file:///d:/nightowl/report/AI_USAGE_LOG.md)).
- Complete automated test suite (`python -m unittest discover -s tests -v`): **26 / 26 tests passing**.
