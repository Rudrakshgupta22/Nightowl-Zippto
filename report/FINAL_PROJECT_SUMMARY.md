# Zippto Night Owl — Final Project Summary

**India AI Open Round 2 · Data Analyst (Build)**  
**Date:** 26 December 2026  
**Live Dashboard:** https://nightowl-zipto.streamlit.app/  
**GitHub Repository:** https://github.com/Rudrakshgupta22/Nightowl-Zippto  

---

## 1. Executive Summary

Across 16 weeks of Zippto operations (`2026-08-03` through `2026-11-23` IST), we audited and cleaned **340,249** raw order records into **316,981** verified delivered orders, modeled full unit economics across **912** post-launch store-nights, evaluated a **42,000-customer** randomised free-delivery experiment over **eight complete weeks (`2026-09-28` through `2026-11-22`) plus a partial 23 November observation**, and built a 7-page interactive Streamlit BI dashboard.

**Bottom Line:** Zippto Night Owl shows a high **85.72%** observed repeat-order rate and superior on-time delivery (**80.31%** vs. **66.58%** day), but loses **-₹25.62 per night order** (**-₹751,693** total loss) because average volume (**32.17** orders/store-night) trails the **50.14** break-even threshold. Blanket free delivery lifted order frequency (**+14.85%**) with **no statistically significant improvement in night conversion detected** (`p = 0.3773`) or conditional night AOV (`p = 0.7003`), reduced night variable margin per assigned user by **-33.13%** (**-₹12.73/user**; observed treatment–control variable margin gap of **-₹24.70/night order**, `₹34.43` vs. `₹59.13`), and showed a **generally declining weekly lift (with rebounds in Weeks 4 and 6)** down to a **Week 8 point estimate of -0.03% (`95% CI: -7.4% to +7.8%`)**. We recommend discontinuing unconditional free delivery, suspending midnight store operations in Hyderabad and Gurugram (assuming the ₹2,300/store-night operating cost is avoidable when overnight shifts close), and testing MOV-gated free delivery hypotheses in Bengaluru and Mumbai.

---

## 2. Phase-by-Phase Deliverables & Verification

### Phase 1 — Data Intelligence & Cleaning
- Reconciled all profiling checkpoints: `340,249` raw rows → `102,224` UTC (`legacy_pos`) normalized to IST → `102,359` city variants standardized → `3,702` duplicate `order_id` rows removed → `900` distinct test orders excluded (`917` raw rows) → `316,981` delivered orders retained, `10,005` linked `-R` refund transactions, and `8,661` cancelled orders separated (`18,666` non-delivered rows excluded).
- **Verification**: 9/9 checks pass in [src/validation.py](../src/validation.py); Python-vs-SQLite parity verified in [tests/test_cleaning.py](../tests/test_cleaning.py).

### Phase 2 — Unit Economics & 12 Business Questions
- All 12 business questions in [questions.md](../questions.md) answered and cross-validated between Python ([src/questions.py](../src/questions.py)) and SQLite ([sql/03_questions.sql](../sql/03_questions.sql)).
- Complete `16 stores × 57 days = 912` store-night calendar (`₹2,097,600` fixed cost, explicitly retaining `16` zero-order store-nights = `₹36,800` on `2026-11-23`).
- Reconciled across store, city, hour-band, and company totals, plus 3 independent second-method aggregate verifications in [tests/test_finance.py](../tests/test_finance.py).

### Phase 3 — Experiment Readout (M4, 42,000 Experiment-Assigned Customers)
- **Randomisation**: `21,098` `free_delivery` vs. `20,902` `control` (`p = 0.3389`), balanced cities (`p = 0.4925`), small pre-launch activity/tenure differences (`|SMD| <= 0.031`) verified via HC1 OLS sensitivity.
- **Outcomes (5,000 User-Level Bootstrap Replicates; p-values unadjusted for multiple comparisons)**:
  - Night Conversion (Primary): `21.53%` vs. `21.18%` (`+0.35 pp`, `p = 0.3773`, NS)
  - Night Orders / User (Primary): `0.7467` vs. `0.6501` (`+14.85%`, `p = 0.0002`, Sig)
  - Night Variable CM / User (Primary): `₹25.71` vs. `₹38.44` (`-33.13%`, `p = 0.0002`, Sig)
  - Night GMV / User (Secondary ITT Spend): `₹355.09` vs. `₹308.51` (`+15.10%`, `p = 0.0002`, Sig)
  - Night AOV (Exploratory, Conditional on `>=1` Night Order): `₹475.54` vs. `₹474.54` (`+₹0.99`, `p = 0.7003`, NS)
  - Weekly Lift Trend (Weeks 1–8): Generally declining with rebounds in Weeks 4 and 6; Week 7 (+7.47%, uncentered ratio percentile 95% CI `+0.2% to +16.5%`, mean-centered two-sided bootstrap `p = 0.0630` / Welch `p = 0.0620`, non-significant under the null test); Week 8 point estimate `-0.03%` (`95% CI: -7.4% to +7.8%`; slope `-4.26 pp/week`, `p = 0.0022`)
  - Day Orders / User (Exploratory Cannibalisation): `3.4539` vs. `3.4213` (`+0.95%`, `p = 0.2651` unadjusted; `p = 0.1121` HC1 OLS adjusted — no statistically significant evidence of daytime cannibalisation was detected)

### Phase 4 & Phase 5 — Dashboard, CFO Memo & QA
- Deployed 7-page dark-theme Streamlit + Plotly + DuckDB dashboard ([app.py](../app.py)) at [https://nightowl-zipto.streamlit.app/](https://nightowl-zipto.streamlit.app/).
- Completed 1-page CFO Decision Memo ([CFO_MEMO.pdf](CFO_MEMO.pdf)) and honest AI Judgment Log ([AI_USAGE_LOG.md](AI_USAGE_LOG.md)).
- Complete automated test suite (`python -m unittest discover -s tests -v`): **26 / 26 tests passing**.
