# Zippto Night Owl — Experiment Results & Business Recommendation (Phase 3)

## 1. Headline Findings at a Glance

Over **eight complete weeks (`2026-09-28` through `2026-11-22` IST) plus a partial 23 November 2026 observation**, across **42,000 experiment-assigned customers** (`21,098` `free_delivery`, `20,902` `control`):

1. **Free delivery drove +14.85% more night orders**, raising orders per assigned user from `0.6501` to `0.7467` (`+0.0966`, `95% CI: +0.0672 to +0.1258`, `p = 0.0002`, primary outcome).
2. **No statistically significant improvement in night conversion was detected**: Night conversion moved only `+0.35 pp` (`21.53%` vs `21.18%`, `95% CI: -0.43 to +1.14 pp`, `p = 0.3773`, primary outcome). Detectable volume lift came from higher order frequency among converted users rather than a statistically detectable expansion in unique night buyers.
3. **No statistically significant difference in conditional night AOV**: Night AOV (conditional on `>=1` night order) was `₹475.54` vs `₹474.54` (`+₹0.99`, `p = 0.7003`, exploratory), while the unconditional intent-to-treat spending metric (**Night GMV per assigned user**) rose **+15.10%** (`₹355.09` vs `₹308.51`, `p = 0.0002`).
4. **Night variable contribution margin fell significantly**: Night variable contribution per assigned user fell **-33.13%** from `₹38.44` to `₹25.71` (`-₹12.73/user`, `95% CI: -₹14.41 to -₹11.10`, `p = 0.0002`, primary outcome). Exploratory total (Night + Day) variable contribution per user fell `-2.14%` (`-₹7.75/user`, `p = 0.0144`).
5. **Weekly lift was generally declining, with rebounds in Weeks 4 and 6**: Relative lift moved from `+36.57%` in Week 1 to a **Week 8 point estimate of -0.03% (`95% CI: -7.4% to +7.8%`)** (`p = 0.0022` trend), consistent with a fading promotional spike rather than durable habit formation.
6. **No daytime cannibalisation detected**: Exploratory day orders per user were slightly higher in treatment (`3.4539` vs `3.4213`, `+0.95%`, `p = 0.2651` unadjusted; `p = 0.1121` pre-launch adjusted).

*(All reported p-values are unadjusted for multiple outcome comparisons.)*

---

## 2. Dashboard-Ready Visuals

- Weekly novelty decay (Weeks 1–8 + Nov 23 partial): [experiment_weekly_novelty.png](charts/experiment_weekly_novelty.png)
- Experiment lift & 95% CI summary: [experiment_lift_summary.png](charts/experiment_lift_summary.png)
- Baseline balance SMD plot: [experiment_baseline_balance.png](charts/experiment_baseline_balance.png)
- City-level night contribution vs fixed store costs: [experiment_city_night_cm.png](charts/experiment_city_night_cm.png)

---

## 3. Business Interpretation & Recommendation

**Do NOT roll out blanket unconditional free delivery for Night Owl.**
- At the current `₹475` night AOV and `22%` goods margin, waiving the delivery fee compresses variable contribution from `₹59.13` to `₹34.43` per night order—meaning a store would need **66.8 orders/night** (vs `38.9` under paid delivery) just to cover the `₹2,300` fixed store-night cost.
- Moreover, weekly lift generally declined over the 8 complete weeks (ending at a Week 8 point estimate of `-0.03%`, `95% CI: -7.4% to +7.8%`), leaving Zippto with lower unit margins without durable incremental volume.
- **Recommended next steps**: Sunset unconditional free delivery; test **minimum-order-value (MOV) gated free delivery** (proposed hypothesis thresholds of `₹650–₹700` to lift AOV and protect variable margin) and focus night store hours on higher-density cities (**Bengaluru** and **Mumbai**) while suspending or restructuring under-utilized night stores in **Hyderabad** (`22.2` orders/night) and **Gurugram** (`23.0` orders/night), assuming the ₹2,300/store-night operating cost is avoidable when overnight hours are closed.

---

## 4. Machine-Readable Output Files (`data/cleaned/`)
- [experiment_randomisation_checks.csv](../data/cleaned/experiment_randomisation_checks.csv)
- [experiment_summary.csv](../data/cleaned/experiment_summary.csv)
- [experiment_weekly_novelty.csv](../data/cleaned/experiment_weekly_novelty.csv)
