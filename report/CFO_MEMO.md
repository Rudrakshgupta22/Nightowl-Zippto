# MEMORANDUM — ZIPPTO NIGHT OWL UNIT ECONOMICS & FREE DELIVERY DECISION

**To:** Chief Financial Officer, Zippto  
**From:** Data Analytics & Experimentation Team  
**Date:** 26 December 2026  
**Scope:** 16-Week Dataset (316,981 Delivered Orders; 42,000 Experiment-Assigned Customers)  
**Subject:** Discontinue Blanket Free Delivery on Night Owl; Restructure Low-Density Night Operations  

---

## Decision & Executive Summary

**Zippto should immediately discontinue unconditional free delivery on Night Owl and suspend midnight operations in Hyderabad and Gurugram, while testing a targeted minimum-order-value (MOV) pricing experiment in Bengaluru and Mumbai before committing permanent capital to the 00:00–04:00 IST window.** Although Night Owl shows an `85.72%` observed repeat-order rate and strong SLA execution (`80.31%` on-time vs. `66.58%` day), the service currently loses **₹751,693** (**-₹25.62 per night order** vs. **+₹94.88 per day order**), and all four cities remain unprofitable at night after accounting for the ₹2,300/store-night fixed operating cost.

---

## Three Strongest Pieces of Evidence

1. **Structural Unit-Economics Deficit & Store Break-Even Gap:** Across 912 store-nights (`16` night-enabled stores × `57` days through 23 Nov, including `16` zero-order store-nights on 23 Nov costing ₹36,800), Night Owl generated ₹1,345,907 in variable contribution (`+₹45.87/order`) against ₹2,097,600 in fixed store-night costs, resulting in a **-₹751,693 net loss (-₹25.62/order)**. Actual volume averages **32.17 orders/store-night**, well below the **50.14 orders/store-night** break-even threshold. All four cities lose money at night: **Bengaluru** (**-₹5.61/order**, `44.17` orders/night), **Mumbai** (**-₹13.36/order**, `39.36`), **Gurugram** (**-₹55.24/order**, `22.98`), and **Hyderabad** (**-₹56.49/order**, `22.20`).
2. **Free Delivery Eroded Variable Margin Without Detectable Conversion or AOV Gains:** Across eight complete experiment weeks (`2026-09-28` through `2026-11-22`) plus a partial 23 November observation covering **42,000 experiment-assigned customers** (`21,098` free delivery vs. `20,902` control), free delivery lifted night order frequency by **+14.85%** (`0.7467` vs. `0.6501` orders/user, `p = 0.0002`), with no statistically significant evidence of daytime cannibalisation detected (`p = 0.2651`). However, **no statistically significant improvement in night conversion was detected** (`21.53%` vs. `21.18%`, `+0.35 pp`, `p = 0.3773`) and conditional night AOV showed no significant change (`₹475.54` vs. `₹474.54`, `+₹0.99`, `p = 0.7003`). The observed treatment–control difference in variable contribution per night order was `-₹24.70/order` (`₹34.43` vs. `₹59.13`), cutting **night variable contribution per assigned user by -₹12.73** (`₹25.71` vs. `₹38.44`, `-33.13%`, `p = 0.0002`).
3. **Weekly Order Lift Generally Declined Across Weeks 1–8:** Weekly relative order lift was **generally declining, with rebounds in Weeks 4 and 6**—falling from **+36.57%** (Week 1) and **+27.19%** (Week 2) to a **Week 8 point estimate of -0.03% (`95% CI: -7.4% to +7.8%`)** (linear slope `-4.26 pp/week`, `p = 0.0022`), consistent with fading promotional novelty rather than sustained lift.

---

## Financial Implications & Main Business Risks

- **Financial Implications:** The observed treatment–control difference in variable contribution per night order is `-₹24.70/order` (`₹34.43` vs. `₹59.13`, alongside the `-₹12.73/user` ITT variable margin impact); ending fee waivers removes this subsidy on future orders (control economics correspond to a `~38.9` orders/night break-even vs. `66.8` under treatment, though realized post-test margins depend on future mix). Suspending night hours in Hyderabad (`-₹285,900` loss) and Gurugram (`-₹289,422` loss) eliminates **76.5% (₹575,322)** of Night Owl losses **assuming the ₹2,300/store-night operating cost is avoidable when overnight shifts are closed**, while keeping Bengaluru and Mumbai stores open preserves the markets closest to break-even during pricing tests.
- **Main Business Risks:** (1) Removing free delivery may reduce order frequency among the `85.72%` observed repeat-order night cohort; (2) keeping low-volume night shifts open reduces combined company net contribution (while standalone daytime operations remain healthy at `+₹94.88/order`, `+₹13.70M` total); (3) minor baseline imbalances in pre-launch activity (`+1.05 pp`, `SMD = +0.031`) exist, though adjusted OLS sensitivity checks confirm our conclusions hold.

---

## Recommended Next Experiment & Proposed Decision Rule

- **Proposed Next Experiment (Hypotheses Only):** Run a 4–6 week controlled pricing experiment in **Bengaluru and Mumbai only** evaluating *proposed hypothesis* minimum-order-value (MOV) gated free delivery (e.g., baskets `>= ₹650–₹700` vs. paid-delivery control) paired with high-margin night bundles to lift AOV above `₹475`. *These MOV thresholds are hypotheses to test, not established results.*
- **Proposed Decision Rule to Change Recommendation:** Zippto should expand Night Owl or reinstate broader fee waivers **only if** a controlled test demonstrates across **4+ consecutive steady-state weeks** (post-Week 2): **(1)** **incremental variable contribution per assigned user versus paid-delivery control is positive with a 95% confidence interval excluding zero**, **(2)** variable CM `>= ₹55` per night order, and **(3)** sustained store-night demand `>= 50` orders/store-night (or positive store-level net CM after ₹2,300/night).
