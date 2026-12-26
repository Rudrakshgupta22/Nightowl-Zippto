# MEMORANDUM — ZIPPTO NIGHT OWL UNIT ECONOMICS & FREE DELIVERY DECISION

**To:** Chief Financial Officer, Zippto  
**From:** Data Analytics & Experimentation Team  
**Date:** 26 December 2026  
**Subject:** Discontinue Blanket Free Delivery on Night Owl; Restructure Low-Density Night Operations  

---

## Decision & Executive Summary

**Zippto should immediately discontinue unconditional free delivery on Night Owl and pause midnight operations in Hyderabad and Gurugram, while testing a targeted minimum-order-value (MOV) pricing experiment in Bengaluru and Mumbai before committing permanent capital to the 00:00–04:00 IST window.** Although Night Owl exhibits strong customer stickiness (`85.72%` night repeat rate) and superior SLA performance (`80.31%` on-time vs. `66.58%` during the day), the service currently loses **₹751,693** (**-₹25.62 per night order** vs. **+₹94.88 per day order**), and all four cities remain unprofitable at night after accounting for the ₹2,300/store-night fixed operating cost.

---

## Three Strongest Pieces of Evidence

1. **Structural Unit-Economics Deficit & Store Break-Even Gap:** Across 912 store-nights (`16` night-enabled stores × `57` days, including `16` zero-order store-nights on 23 Nov costing ₹36,800), Night Owl generated ₹1,345,907 in variable contribution (`+₹45.87/order`) against ₹2,097,600 in fixed store-night costs, resulting in a **-₹751,693 net loss (-₹25.62/order)**. Actual volume averages **32.17 orders/store-night**, well below the **50.14 orders/store-night** break-even requirement. Even our highest-volume cities lose money at night: **Bengaluru** (**-₹5.61/order**, `44.17` orders/night), **Mumbai** (**-₹13.36/order**, `39.36`), **Gurugram** (**-₹55.24/order**, `22.98`), and **Hyderabad** (**-₹56.49/order**, `22.20`).
2. **Free Delivery Destroyed Variable Margin Without Adding New Users or Basket Size:** In our 42,000-user randomised experiment (`21,098` free delivery vs. `20,902` control), free delivery lifted night order frequency by **+14.85%** (`0.7467` vs. `0.6501` orders/user, `p = 0.0002`), with no detectable daytime cannibalisation (`p = 0.2651`). However, it produced **no statistically significant lift in night user conversion** (`21.53%` vs. `21.18%`, `+0.35 pp`, `p = 0.3773`) or **night AOV** (`₹475.54` vs. `₹474.54`, `+₹0.99`, `p = 0.7003`). Waiving delivery fees compressed per-order variable margin from `₹59.13` to `₹34.43`, driving **night variable contribution per assigned user down by -₹12.73** (`₹25.71` vs. `₹38.44`, `-33.13%`, `p = 0.0002`).
3. **Demand Lift Decayed Completely to Zero by Week 8:** Weekly relative order lift fell monotonically across the eight complete launch weeks—from **+36.57%** (Week 1) and **+27.19%** (Week 2) to **+7.47%** (Week 7) and **-0.03%** in Week 8 (`slope = -4.26 pp/week`, `p = 0.0022`). Blanket fee waivers generated a short-lived promotional spike rather than durable customer habit.

---

## Financial Implications & Main Business Risks

- **Financial Implications:** Ending blanket free delivery restores unit variable contribution toward control economics (`~₹59/order`), reducing the store break-even threshold from `66.8` orders/night (treatment) to `~38.9` orders/night (control). Pausing or consolidating the 8 night stores in Hyderabad and Gurugram eliminates **₹575,322** (**76.5%** of total night losses), while retaining Bengaluru and Mumbai stores (currently within `5–12` orders/night of break-even) limits downside while pricing tests run.
- **Main Business Risks:** (1) Removing free delivery may cause short-term churn among high-frequency price-sensitive repeaters (`85.72%` repeat base); (2) keeping under-utilized dark stores open overnight dilutes daytime profitability (`+₹94.88/order`); (3) minor baseline differences in pre-launch activity (`+1.05 pp`, `SMD = +0.031`) exist in the experiment data, though covariate-adjusted sensitivity checks confirm our conclusions hold.

---

## Recommended Next Experiment & Decision-Changing Threshold

- **Proposed Next Experiment (Hypotheses Only):** Run a 4–6 week randomised pricing test in **Bengaluru and Mumbai only** evaluating **minimum-order-value (MOV) gated free delivery** (e.g., *proposed hypothesis thresholds* of free delivery above `₹650` or `₹700` vs. standard `₹25` delivery fee control) paired with curated high-margin midnight bundles to lift basket size above the current `₹475` AOV. *These thresholds are proposed experimental hypotheses, not established results.*
- **Threshold to Change Recommendation:** Zippto should expand Night Owl or restore broader fee waivers **only if** a controlled test demonstrates, over at least **4 consecutive steady-state weeks** (post-Week 2 novelty): **(1)** variable contribution per night order `>= ₹55`, **(2)** sustained store-night demand `>= 50` orders/store-night (or positive store-level net CM after ₹2,300/night fixed cost), and **(3)** non-negative variable contribution per assigned user (`p < 0.05`).
