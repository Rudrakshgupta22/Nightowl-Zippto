# Zippto Night Owl — Free Delivery Experiment Analysis (M4)

## 1. Executive Summary

Zippto ran a randomised controlled experiment spanning **eight complete calendar weeks (`2026-09-28` through `2026-11-22` IST) plus a partial 23 November 2026 observation**, assigning **42,000 experiment-assigned customers** to either **Free Delivery** (`N = 21,098`, 50.23%) or **Control** (`N = 20,902`, 49.77%) for Night Owl orders (`00:00–03:59` IST).

**Core Verdict**: Free delivery **succeeded in driving +14.85% more night orders per assigned user** (`0.7467` vs `0.6501`, `p = 0.0002`), with **no detectable daytime cannibalisation** (`+0.95%` day orders, `p = 0.2651`). However:
1. **No statistically significant improvement in night conversion was detected**: Night conversion moved by `+0.35 pp` (`21.53%` vs `21.18%`, `95% CI: -0.43 to +1.14 pp`, `p = 0.3773`), meaning the detectable order lift came from higher order frequency among converted users rather than a statistically detectable expansion in unique night customers.
2. **Night variable contribution per assigned user fell significantly**: Waiving delivery fees dropped variable contribution per night order (`₹34.43` vs `₹59.13`), causing **night variable contribution per assigned user to fall -33.13%** (`₹25.71` vs `₹38.44`, `-₹12.73/user`, `p = 0.0002`).
3. **Weekly lift generally declined across the 8 complete weeks**: Weekly relative lift was **generally declining, with rebounds in Weeks 4 and 6**, moving from **+36.57% in Week 1** to a **Week 8 point estimate of -0.03% (`95% CI: -7.4% to +7.8%`)** (linear slope `-4.26 pp/week`, `p = 0.0022`).

---

## 2. Randomisation & Baseline Balance Checks

An allocation-size check (`50.23%` vs `49.77%`, `p = 0.3389`) confirms only that total arm sizes match a 50/50 split; it does **not** establish covariate balance. We therefore tested city mix and pre-launch behaviour (`2026-08-03` to `2026-09-27`) across all 42,000 experiment-assigned users:

| Baseline Feature | Free Delivery (`N=21,098`) | Control (`N=20,902`) | Diff | SMD | Test & p-value |
|---|---:|---:|---:|---:|---|
| Allocation share | 50.23% | 49.77% | +0.47 pp | — | Chi-square: `p = 0.3389` |
| City mix (4 cities) | 34.4% BLR / 30.3% MUM / 17.7% GUR / 17.7% HYD | 34.1% BLR / 29.9% MUM / 18.2% GUR / 17.9% HYD | max 0.50 pp | `|SMD| <= 0.013` | 4×2 Chi-square: `p = 0.4925` |
| Pre-launch orders / user | 3.4076 | 3.4141 | -0.0065 | -0.0021 | Welch t: `p = 0.8257` (MWU `0.5467`) |
| Pre-launch GMV / user | ₹1,961.78 | ₹1,972.91 | -₹11.13 | -0.0061 | Welch t: `p = 0.5337` (MWU `0.7694`) |
| Pre-launch AOV (active users) | ₹575.66 | ₹578.49 | -₹2.83 | -0.0158 | Welch t: `p = 0.1335` (MWU `0.1185`) |
| Pre-launch active rate (`>=1` order) | 86.82% | 85.77% | +1.05 pp | +0.0306 | Pearson chi-square: `p = 0.0017` |
| Signup tenure (days to launch) | 253.62 | 256.57 | -2.95 days | -0.0255 | Welch t: `p = 0.0088` (MWU `0.0089`) |

**Interpretation**: City mix, pre-launch orders, GMV, and AOV are tightly balanced (`|SMD| < 0.016`, `p > 0.13`). Due to high sample size (`N = 42,000`), minor differences in `pre_launch_active_rate` (`+1.05 pp`, `SMD = +0.0306`) and `signup_tenure_days` (`-2.95 days`, `SMD = -0.0255`) reach statistical significance, though both remain well inside the standard `|SMD| < 0.10` balance threshold. We include pre-launch-adjusted OLS sensitivity checks below to confirm this does not drive our findings.

---

## 3. Core Experiment Outcomes (All 42,000 Experiment-Assigned Users)

Reported p-values are unadjusted for multiple outcome comparisons; primary outcomes are `Night Orders / Assigned User`, `Night Conversion`, and `Night Variable CM / Assigned User`, while the remaining rows are secondary or exploratory outcomes.

| Metric | Outcome Tier | Free Delivery | Control | Abs Diff (95% CI) | Rel Lift (95% CI) | p-value (unadj.) | Significant at α=0.05? |
|---|---|---:|---:|---|---|---:|---|
| **Night Conversion (%)** (`>=1` night order) | Primary | 21.53% (`4,542/21,098`) | 21.18% (`4,426/20,902`) | `+0.35 pp` (`-0.43` to `+1.14 pp`) | `+1.67%` (`-2.06%` to `+5.40%`) | `0.3773` (2-prop z) | **No** |
| **Night Orders / Assigned User** | Primary | 0.7467 (`15,754` orders) | 0.6501 (`13,589` orders) | `+0.0966` (`+0.0672` to `+0.1258`) | `+14.85%` (`+10.17%` to `+19.74%`) | `0.0002` (boot) | **Yes** |
| **Night Variable CM / Assigned User** | Primary | ₹25.71 | ₹38.44 | `-₹12.73` (`-₹14.41` to `-₹11.10`) | `-33.13%` (`-36.59%` to `-29.64%`) | `0.0002` (boot) | **Yes** |
| **Night GMV / Assigned User (ITT Spend)** | Secondary | ₹355.09 | ₹308.51 | `+₹46.57` (`+₹32.36` to `+₹60.98`) | `+15.10%` (`+10.23%` to `+20.22%`) | `0.0002` (boot) | **Yes** |
| **Night AOV (Conditional Cluster Ratio)** | Exploratory | ₹475.54 | ₹474.54 | `+₹0.99` (`-₹4.27` to `+₹6.23`) | `+0.21%` (`-0.89%` to `+1.32%`) | `0.7003` (boot) | **No** |
| **Day Orders / Assigned User** | Exploratory | 3.4539 | 3.4213 | `+0.0326` (`-0.0263` to `+0.0895`) | `+0.95%` (`-0.76%` to `+2.64%`) | `0.2651` (boot) | **No** |
| **Total Orders / Assigned User** | Exploratory | 4.2006 | 4.0714 | `+0.1292` (`+0.0628` to `+0.1961`) | `+3.17%` (`+1.53%` to `+4.86%`) | `0.0004` (boot) | **Yes** |
| **Day Variable CM / Assigned User** | Exploratory | ₹328.66 | ₹323.68 | `+₹4.98` (`-₹1.04` to `+₹10.97`) | `+1.54%` (`-0.32%` to `+3.42%`) | `0.1040` (boot) | **No** |
| **Total Variable CM / Assigned User** | Exploratory | ₹354.37 | ₹362.12 | `-₹7.75` (`-₹14.07` to `-₹1.54`) | `-2.14%` (`-3.86%` to `-0.43%`) | `0.0144` (boot) | **Yes** |

---

## 4. Variable Margin vs. Fixed Store-Night Profitability

- **Variable Contribution (Causal Arm Comparison)**: On night orders, `free_delivery` generated `₹542,388.66` (`₹25.71/user`, `₹34.43/order`) vs `control` `₹803,518.29` (`₹38.44/user`, `₹59.13/order`). Even after accounting for all 21,098 vs 20,902 zero-order users, waiving delivery fees reduced variable margin by **-₹12.73 per assigned user** (`-₹268,664` aggregate night variable margin gap vs equal-rate control).
- **Fixed Store-Night Operating Costs (`₹2,097,600.00`)**: Across the 57-day window (`2026-09-28` to `2026-11-23`), the 16 night-enabled stores incurred `912 × ₹2,300 = ₹2,097,600.00` (`₹2,060,800.00` across 896 active store-nights + `₹36,800.00` across 16 zero-order store-nights on `2026-11-23`).
- **Overall Service Profitability**: Combined Night variable contribution (`₹1,345,906.95`) minus fixed store-night costs (`₹2,097,600.00`) yields a service-wide net night loss of **-₹751,693.05** (`-₹25.62/order`).
- **Allocation Caveat**: When pro-rata order-allocated store costs (`₹2,300 / store_night_orders`) are subtracted per user (`₹52.40/user` in treatment vs `₹45.70/user` in control), treatment net allocated margin looks worse (`-₹26.69` vs `-₹7.26/user`, `p = 0.0002`), **but** fixed store costs do not scale linearly with orders in the short run; variable contribution is the cleanest causal metric for evaluating a per-order fee waiver.

---

## 5. Weekly Novelty Trend (Eight Complete Weeks Through 22 Nov + Partial 23 Nov)

| Week | Dates (IST) | Complete Week? | Free Delivery / User | Control / User | Rel Lift (95% CI) | p-value (unadj.) |
|---|---|---|---:|---:|---|---:|
| Week 1 | `2026-09-28` to `2026-10-04` | Yes | 0.1084 (`2,287`) | 0.0794 (`1,659`) | **+36.57%** (`+26.6%` to `+46.7%`) | `0.0005` |
| Week 2 | `2026-10-05` to `2026-10-11` | Yes | 0.1003 (`2,117`) | 0.0789 (`1,649`) | **+27.19%** (`+17.8%` to `+37.2%`) | `0.0005` |
| Week 3 | `2026-10-12` to `2026-10-18` | Yes | 0.0954 (`2,012`) | 0.0851 (`1,779`) | **+12.05%** (`+4.2%` to `+20.6%`) | `0.0040` |
| Week 4 | `2026-10-19` to `2026-10-25` | Yes | 0.0904 (`1,908`) | 0.0790 (`1,652`) | **+14.42%** (`+6.3%` to `+23.3%`) | `0.0005` |
| Week 5 | `2026-10-26` to `2026-11-01` | Yes | 0.0883 (`1,863`) | 0.0801 (`1,675`) | **+10.19%** (`+2.6%` to `+19.0%`) | `0.0140` |
| Week 6 | `2026-11-02` to `2026-11-08` | Yes | 0.0917 (`1,934`) | 0.0815 (`1,703`) | **+12.51%** (`+4.2%` to `+21.0%`) | `0.0030` |
| Week 7 | `2026-11-09` to `2026-11-15` | Yes | 0.0880 (`1,856`) | 0.0819 (`1,711`) | **+7.47%** (`+0.2%` to `+16.5%`, uncentered ratio percentile CI) | `0.0630` (mean-centered boot; Welch `0.0620`) |
| Week 8 | `2026-11-16` to `2026-11-22` | Yes | 0.0842 (`1,777`) | 0.0843 (`1,761`) | **-0.03%** (`-7.4%` to `+7.8%`) | `0.9925` |
| Nov 23 (Partial) | `2026-11-23` (1 day) | **No** | 0.0000 (`0`) | 0.0000 (`0`) | N/A (0 delivered night orders) | — |

- **Trend**: Linear regression across Weeks 1–8 yields a slope of **-4.26 pp/week** (`R² = 0.814`, `p = 0.0022`). Relative lift was **generally declining, with rebounds in Weeks 4 and 6**, reaching a **Week 8 point estimate of -0.03% with a 95% CI of -7.4% to +7.8%**. Note on Week 7: the 95% CI (`+0.2% to +16.5%`) is an uncentered percentile bootstrap on the relative ratio (`2,000` draws, seed `20261035`), whereas `p = 0.0630` uses a mean-centered two-sided bootstrap test on `boot_diff` (matching Welch's `p = 0.0620`); under the null test Week 7 is non-significant at α = 0.05.
- **Why declining lift suggests novelty but does not prove it**: Free delivery order rate fell from `0.1084` (W1) to `0.0842` (W8) while control stayed stable (`0.0794` to `0.0843`), which is consistent with a **novelty effect** (early promotional excitement wearing off). However, a declining lift curve alone does not *prove* pure novelty because other mechanisms can produce the same pattern: (a) organic awareness / word-of-mouth catch-up in control (`0.0789` → `0.0843`), (b) intertemporal demand pull-forward or stockpiling in Weeks 1–2, or (c) promotional fatigue / exhaustion of price-elastic night occasions.

---

## 6. Daytime Cannibalisation Check (Exploratory)

- **Unadjusted**: `day_orders_per_user` is `3.4539` (`free_delivery`) vs `3.4213` (`control`), a `+0.0326` (`+0.95%`) difference (`95% CI: -0.0263 to +0.0895`, `p = 0.2651`, **not significant**). Total orders (`day + night`) increased by `+0.1292` orders/user (`+3.17%`, `p = 0.0004`).
- **Pre-Launch Adjusted Sensitivity (HC1 OLS controlling for `pre_active` and `pre_orders`)**:
  - `day_orders_per_user` diff: `+0.0368` (`SE = 0.0232`, `p = 0.1121`) — still non-significant and slightly positive.
  - `night_orders_per_user` diff: `+0.0967` (`SE = 0.0151`, `p = 1.59e-10`).
  - `total_orders_per_user` diff: `+0.1335` (`SE = 0.0276`, `p = 1.29e-06`).
- **Conclusion**: No statistically significant evidence of daytime cannibalisation was detected (`+0.0326` unadjusted, `p = 0.2651`; `+0.0368` HC1 OLS adjusted, `p = 0.1121`), which is consistent with no statistically significant negative substitution. However, we cannot rule out tiny negative substitution smaller than the confidence interval lower bound (`-0.026` day orders/user).
