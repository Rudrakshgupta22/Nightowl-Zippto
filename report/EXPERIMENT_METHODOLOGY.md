# Zippto Night Owl — Experiment Statistical Methodology (Phase 3)

All statistical procedures are implemented in [analysis/experiment.py](../analysis/experiment.py) using `scipy.stats` (`1.15.3`), `numpy` (`2.2.6`), and `pandas`, with fixed seed `DEFAULT_SEED = 20260928` and `5,000` user-level bootstrap replicates (`2,000` per individual week in novelty analysis).

---

## 1. Analysis Hierarchy & Multiple-Testing Disclosure

- **Primary Analysis Outcomes**: Pre-specified core evaluation metrics for the Free Delivery experiment are (1) **Night Orders per Assigned User** (intent-to-treat demand frequency), (2) **Night Conversion Rate** (share of assigned users placing ≥ 1 delivered night order), and (3) **Night Variable Contribution per Assigned User** (intent-to-treat unit margin impact).
- **Secondary & Exploratory Outcomes**: `night_gmv_per_user` (intent-to-treat spending metric across all 42,000 assigned users), conditional `night_aov` (cluster ratio among converted night users), `day_orders_per_user`, `total_orders_per_user`, `day_variable_cm_per_user`, `total_variable_cm_per_user`, weekly novelty slices (Weeks 1–8), and HC1 OLS baseline-adjusted checks are treated as secondary or exploratory analyses.
- **Multiple Comparisons Disclosure**: All reported p-values and 95% confidence intervals are **unadjusted for multiple outcome comparisons** (no Bonferroni, Holm, or Benjamini–Hochberg FDR correction is applied). Readers should weigh marginal exploratory p-values accordingly, whereas the primary frequency (`p = 0.0002`) and variable-margin (`p = 0.0002`) findings remain robust even under conservative family-wise adjustment.

---

## 2. Test-by-Test Documentation

### 2.1 Allocation-Size Check (`scipy.stats.chisquare`)
- **Why selected**: Tests whether observed arm counts (`21,098` vs `20,902`) deviate from an intended 50/50 split.
- **Null / Alternative**: $H_0: p_{\text{treat}} = 0.50$ vs. $H_1: p_{\text{treat}} \neq 0.50$.
- **Interpretation**: `p = 0.3389` fails to reject 50/50 allocation.
- **Limitations**: Only checks sample counts, not whether user attributes are balanced across arms.

### 2.2 City & Pre-Launch Activity Balance (`scipy.stats.chi2_contingency`)
- **Why selected**: Non-parametric test for independence between treatment assignment and categorical covariates (`city`, `pre_launch_active_rate`).
- **Null / Alternative**: $H_0$: covariate distribution is independent of `experiment_group` vs. $H_1$: distributions differ.
- **Interpretation**: City distribution (`p = 0.4925`) is balanced; `pre_launch_active_rate` (`p = 0.0017`) shows a small (`+1.05 pp`, `SMD = +0.0306`) imbalance detectable due to `N = 42,000`.
- **Limitations**: With large `N`, chi-square rejects tiny imbalances of negligible practical impact; therefore Standardized Mean Differences (`SMD`) are reported alongside p-values.

### 2.3 Pre-Launch Numerical Balance (`ttest_ind(..., equal_var=False)` & `mannwhitneyu`)
- **Why selected**: Welch's t-test handles unequal variances; Mann-Whitney U checks robustness to right-skewed order/GMV distributions.
- **Null / Alternative**: $H_0: \mu_T = \mu_C$ (Welch) / identical distribution location (MWU) vs. $H_1$: unequal means/locations.
- **Interpretation**: `pre_orders` (`p = 0.8257`), `pre_gmv` (`p = 0.5337`), and `pre_aov` (`p = 0.1335`) are balanced; `signup_tenure_days` differs slightly (`-2.95 days`, `SMD = -0.0255`, `p = 0.0088`).
- **Limitations**: Only observable pre-launch covariates are tested; unobservable confounding cannot be ruled out directly, though `|SMD| <= 0.031` is very small.

### 2.4 Night Conversion (`analyze_conversion` — Two-Proportion Z-Test)
- **Why selected**: Standard large-sample test for comparing two independent Bernoulli proportions (`N > 20,000` per arm).
- **Null / Alternative**: $H_0: p_{\text{treat}} = p_{\text{control}}$ vs. $H_1: p_{\text{treat}} \neq p_{\text{control}}$, using pooled SE for the z-statistic and unpooled Wald SE for the 95% CI (delta method for relative lift CI).
- **Interpretation**: `z = 0.8829`, `p = 0.3773` fails to reject $H_0$; no statistically significant improvement in night conversion was detected (`+0.35 pp`, `95% CI: -0.43 to +1.14 pp`).
- **Limitations**: Evaluates binary conversion (`>=1` night order) only; does not capture order frequency among converted users.

### 2.5 Frequency, Intent-to-Treat Spending, and Variable Contribution (`bootstrap_mean_diff`)
- **Why selected**: Order counts and per-user GMV/margin are zero-inflated (~79% zeros) and right-skewed. Non-parametric user-level bootstrap (`5,000` replicates) avoids normality assumptions while respecting the user as the unit of randomisation.
- **Intent-to-Treat Spending Metric**: **`night_gmv_per_user`** (`₹355.09` vs `₹308.51`, `+15.10%`, `p = 0.0002`) is the unconditional intent-to-treat spending metric across all 42,000 assigned users, preserving zero-order users in the denominator to measure total customer revenue impact separately from conditional basket size (AOV).
- **Null / Alternative**: $H_0: \mu_T - \mu_C = 0$ vs. $H_1: \mu_T - \mu_C \neq 0$. Two-sided p-value computed from centered null bootstrap distribution and cross-checked with Welch's t-test (unadjusted for multiple comparisons).
- **Interpretation**: Significant positive lift in `night_orders_per_user` (`+14.85%`, `p = 0.0002`) and `night_gmv_per_user` (`+15.10%`, `p = 0.0002`), paired with significant *decline* in `night_variable_cm_per_user` (`-33.13%`, `p = 0.0002`) and exploratory `total_variable_cm_per_user` (`-2.14%`, `p = 0.0144`).
- **Limitations**: Intent-to-treat across all 42,000 assigned users captures average causal effect of assignment rather than per-protocol promo redemption; extreme heavy users increase variance.

### 2.6 Night AOV (`bootstrap_ratio_diff` — Conditional Cluster Bootstrap)
- **Why selected**: Order-level AOV (`sum(GMV) / sum(orders)`) is a **ratio of random variables** where multiple orders from the same customer are correlated. Resampling *users* (not individual orders) preserves within-user correlation.
- **Null / Alternative**: $H_0: \text{AOV}_T = \text{AOV}_C$ vs. $H_1: \text{AOV}_T \neq \text{AOV}_C$ among night-ordering users.
- **Interpretation**: `+₹0.99` (`+0.21%`, `95% CI: -₹4.27 to +₹6.23`, `p = 0.7003`) shows no detectable basket-size difference.
- **Limitations (Conditional Outcome & Selection Bias)**: **Night AOV is strictly conditional on users who placed at least one delivered night order (`4,542` treatment vs `4,426` control).** Because post-treatment conditioning selects a subset of users, non-significant conversion differences (`p = 0.3773`) do **not** eliminate selection bias—the underlying *composition* of users choosing to order at night under free delivery could still differ from control (e.g., marginal fee-sensitive users entering while others exit). For unconditional spending effects, rely on the intent-to-treat `night_gmv_per_user` metric instead.

### 2.7 Weekly Novelty Trend (`scipy.stats.linregress` on Weekly Lift %)
- **Why selected**: Quantifies linear time trend in weekly relative lift (%) across the eight complete calendar weeks (`Week 1` through `Week 8`, ending `2026-11-22`; `2026-11-23` is excluded from regression as a partial observation).
- **Null / Alternative**: $H_0$: slope of weekly lift % over weeks 1–8 $= 0$ vs. $H_1$: slope $\neq 0$.
- **Interpretation**: Slope `-4.26 pp/week` (`R² = 0.814`, `p = 0.0022`) indicates a generally declining lift trajectory with rebounds in Weeks 4 and 6, reaching a Week 8 point estimate of `-0.03%` (`95% CI: -7.4% to +7.8%`).
- **Limitations**: Fits an 8-point linear trend (small `df = 6`) and cannot separate novelty decay from control-group catch-up or calendar seasonality without extending the observation window.

### 2.8 Cannibalisation Sensitivity (`analyze_cannibalisation_sensitivity` — HC1 OLS)
- **Why selected**: Exploratory sensitivity check adjusting post-launch `day_orders`, `night_orders`, and `total_orders` for the slight baseline imbalance in `pre_active` and `pre_orders` using heteroskedasticity-consistent (HC1) standard errors.
- **Null / Alternative**: $H_0: \beta_{\text{treat}} = 0$ conditional on pre-launch activity/orders vs. $H_1: \beta_{\text{treat}} \neq 0$.
- **Interpretation**: Adjusted `day_orders` effect (`+0.0368`, `p = 0.1121`) confirms no statistically significant daytime cannibalisation.
- **Limitations**: Linear adjustment assumes additive covariate effects and cannot control for unmeasured confounders.
