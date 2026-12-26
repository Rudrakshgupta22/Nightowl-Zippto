# Zippto Night Owl — Experiment Results & Business Recommendation (Phase 3)

## 1. Headline Findings at a Glance

1. **Free delivery drove +14.85% more night orders**, raising orders per assigned user from `0.6501` to `0.7467` (`+0.0966`, `95% CI: +0.0672 to +0.1258`, `p = 0.0002`).
2. **It did not attract new night customers**: Night conversion moved only `+0.35 pp` (`21.53%` vs `21.18%`, `p = 0.3773`, not significant). Nearly all lift came from existing night users ordering more often.
3. **It did not increase basket size (AOV)**: Night AOV was `₹475.54` vs `₹474.54` (`+₹0.99`, `p = 0.7003`, not significant).
4. **It destroyed unit contribution margin**: Night variable contribution per assigned user fell **-33.13%** from `₹38.44` to `₹25.71` (`-₹12.73/user`, `95% CI: -₹14.41 to -₹11.10`, `p = 0.0002`). Total (Night + Day) variable contribution per user fell `-2.14%` (`-₹7.75/user`, `p = 0.0144`).
5. **The demand lift faded completely by Week 8**: Relative lift decayed from `+36.57%` in Week 1 to `-0.03%` in Week 8 (`p = 0.0022` trend), strongly consistent with a short-lived novelty spike rather than durable habit formation.
6. **No daytime cannibalisation detected**: Day orders per user were slightly higher in treatment (`3.4539` vs `3.4213`, `+0.95%`, `p = 0.2651` unadjusted; `p = 0.1121` pre-launch adjusted).

---

## 2. Dashboard-Ready Visuals

- Weekly novelty decay (Weeks 1–8 + Nov 23 partial): [experiment_weekly_novelty.png](file:///d:/nightowl/report/charts/experiment_weekly_novelty.png)
- Experiment lift & 95% CI summary: [experiment_lift_summary.png](file:///d:/nightowl/report/charts/experiment_lift_summary.png)
- Baseline balance SMD plot: [experiment_baseline_balance.png](file:///d:/nightowl/report/charts/experiment_baseline_balance.png)
- City-level night contribution vs fixed store costs: [experiment_city_night_cm.png](file:///d:/nightowl/report/charts/experiment_city_night_cm.png)

---

## 3. Business Interpretation & Recommendation

**Do NOT roll out blanket unconditional free delivery for Night Owl.**
- At the current `₹475` night AOV and `22%` goods margin, waiving the delivery fee compresses variable contribution from `₹59.13` to `₹34.43` per night order—meaning a store would need **66.8 orders/night** (vs `38.9` under paid delivery) just to cover the `₹2,300` fixed store-night cost.
- Even worse, the `+14.85%` order lift vanished by Week 8 (`-0.03%`), leaving Zippto with permanently lower unit margins and no durable volume advantage.
- **Recommended next steps**: Sunset unconditional free delivery; test **minimum-order-value (MOV) gated free delivery** (e.g., free delivery above `₹600–₹700` to lift AOV and protect variable margin) and concentrate night store hours in high-density cities (**Bengaluru** and **Mumbai**) while pausing or restructuring under-utilized night stores in **Hyderabad** (`22.2` orders/night) and **Gurugram** (`23.0` orders/night).

---

## 4. Machine-Readable Output Files (`data/cleaned/`)
- [experiment_randomisation_checks.csv](file:///d:/nightowl/data/cleaned/experiment_randomisation_checks.csv)
- [experiment_summary.csv](file:///d:/nightowl/data/cleaned/experiment_summary.csv)
- [experiment_weekly_novelty.csv](file:///d:/nightowl/data/cleaned/experiment_weekly_novelty.csv)
