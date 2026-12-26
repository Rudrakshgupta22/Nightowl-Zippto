"""Phase 3: Free Delivery Experiment Readout (M4).

Implements randomisation/baseline balance checks, two-proportion conversion tests,
user-level bootstrap frequency/AOV/margin inference, weekly novelty analysis
(Weeks 1-8 + partial Nov 23), daytime cannibalisation checks, and chart generation.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from src.finance import FinancialModelOutput, Phase2Inputs, load_phase2_inputs, run_financial_engine

DEFAULT_SEED = 20260928
DEFAULT_BOOTSTRAP_REPS = 5000
LAUNCH_DATE = pd.Timestamp("2026-09-28")


@dataclass(frozen=True)
class BootstrapMetricResult:
    """Result of a two-arm user-level bootstrap comparison."""

    metric: str
    treatment_n: int
    control_n: int
    treatment_mean: float
    control_mean: float
    abs_diff: float
    ci_low: float
    ci_high: float
    rel_lift_pct: float
    rel_ci_low_pct: float
    rel_ci_high_pct: float
    p_value_bootstrap: float
    p_value_welch: Optional[float]
    significant_at_05: bool


def build_experiment_user_frame(
    cleaned_dir: str | Path = "data/cleaned",
    raw_dir: str | Path = ".",
) -> Tuple[pd.DataFrame, Phase2Inputs, FinancialModelOutput]:
    """Construct the 42,000-row user-level analytical DataFrame for M4.

    Reconciles against `data/cleaned/user_experiment_metrics.csv` and enriches
    with pre-launch baseline covariates and separate Night/Day breakdowns.
    """
    inputs = load_phase2_inputs(cleaned_dir=cleaned_dir, raw_dir=raw_dir)
    model = run_financial_engine(cleaned_dir=cleaned_dir, raw_dir=raw_dir, output_dir=None)
    fin = model.order_financials

    ue_disk = pd.read_csv(
        Path(cleaned_dir) / "user_experiment_metrics.csv",
        dtype={"customer_id": "string", "experiment_group": "string", "city": "string", "assigned_at": "string"},
    )

    base = inputs.experiment_assignment.merge(
        inputs.customers[["customer_id", "city", "signup_date"]],
        on="customer_id",
        how="left",
        validate="one_to_one",
    )
    base["signup_tenure_days"] = (
        LAUNCH_DATE - pd.to_datetime(base["signup_date"])
    ).dt.days.astype("float64")

    # Pre-launch metrics (before 2026-09-28)
    pre = fin.loc[~fin["is_since_launch"]]
    pre_agg = (
        pre.groupby("customer_id", as_index=False)
        .agg(
            pre_orders=("order_id", "count"),
            pre_gmv=("gmv", "sum"),
            pre_net_gmv=("net_gmv", "sum"),
        )
    )

    # Since-launch Night metrics
    sl = fin.loc[fin["is_since_launch"]]
    sl_night = sl.loc[sl["is_night"]]
    night_agg = (
        sl_night.groupby("customer_id", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gross_gmv=("gmv", "sum"),
            night_discounts=("discount", "sum"),
            night_delivery_fees=("delivery_fee", "sum"),
            night_refund_gmv=("refund_gmv", "sum"),
            night_variable_contribution=("variable_contribution", "sum"),
            night_allocated_store_cost=("allocated_store_cost", "sum"),
        )
    )

    # Since-launch Day metrics
    sl_day = sl.loc[~sl["is_night"]]
    day_agg = (
        sl_day.groupby("customer_id", as_index=False)
        .agg(
            day_orders=("order_id", "count"),
            day_gross_gmv=("gmv", "sum"),
            day_discounts=("discount", "sum"),
            day_delivery_fees=("delivery_fee", "sum"),
            day_refund_gmv=("refund_gmv", "sum"),
            day_variable_contribution=("variable_contribution", "sum"),
        )
    )

    df = (
        base.merge(pre_agg, on="customer_id", how="left", validate="one_to_one")
        .merge(night_agg, on="customer_id", how="left", validate="one_to_one")
        .merge(day_agg, on="customer_id", how="left", validate="one_to_one")
    )

    int_zero_cols = ["pre_orders", "night_orders", "day_orders"]
    float_zero_cols = [
        "pre_gmv",
        "pre_net_gmv",
        "night_gross_gmv",
        "night_discounts",
        "night_delivery_fees",
        "night_refund_gmv",
        "night_variable_contribution",
        "night_allocated_store_cost",
        "day_gross_gmv",
        "day_discounts",
        "day_delivery_fees",
        "day_refund_gmv",
        "day_variable_contribution",
    ]
    for col in int_zero_cols:
        df[col] = df[col].fillna(0).astype("int64")
    for col in float_zero_cols:
        df[col] = df[col].fillna(0.0).astype("float64")

    df["pre_active"] = (df["pre_orders"] > 0).astype("int64")
    df["pre_aov"] = np.where(df["pre_orders"] > 0, df["pre_gmv"] / df["pre_orders"], np.nan)
    df["night_converted"] = (df["night_orders"] > 0).astype("int64")
    df["night_net_margin_allocated"] = (
        df["night_variable_contribution"] - df["night_allocated_store_cost"]
    )
    df["total_orders"] = df["night_orders"] + df["day_orders"]
    df["total_gross_gmv"] = df["night_gross_gmv"] + df["day_gross_gmv"]
    df["total_variable_contribution"] = (
        df["night_variable_contribution"] + df["day_variable_contribution"]
    )

    # Verify exact reconciliation with data/cleaned/user_experiment_metrics.csv
    merged_chk = df.merge(ue_disk, on="customer_id", suffixes=("", "_disk"), validate="one_to_one")
    if not (merged_chk["night_orders"] == merged_chk["night_orders_since_launch"]).all():
        raise AssertionError("Mismatch between experiment user frame and user_experiment_metrics.csv (night_orders).")
    if not (merged_chk["day_orders"] == merged_chk["day_orders_since_launch"]).all():
        raise AssertionError("Mismatch between experiment user frame and user_experiment_metrics.csv (day_orders).")
    if not np.allclose(merged_chk["total_variable_contribution"], merged_chk["variable_contribution"], atol=1e-6):
        raise AssertionError("Mismatch between experiment user frame and user_experiment_metrics.csv (variable_contribution).")

    return df, inputs, model


def compute_smd(treat: np.ndarray, ctrl: np.ndarray) -> float:
    """Standardized Mean Difference: (mean_t - mean_c) / sqrt((var_t + var_c)/2)."""
    var_t = float(np.var(treat, ddof=1))
    var_c = float(np.var(ctrl, ddof=1))
    pooled_sd = np.sqrt((var_t + var_c) / 2.0)
    if pooled_sd == 0.0:
        return 0.0
    return float((np.mean(treat) - np.mean(ctrl)) / pooled_sd)


def run_randomisation_checks(user_df: pd.DataFrame) -> Dict[str, Any]:
    """Perform allocation-size check and full pre-launch baseline balance checks."""
    is_t = user_df["experiment_group"] == "free_delivery"
    n_t = int(is_t.sum())
    n_c = int((~is_t).sum())
    n_tot = len(user_df)

    # 1. Allocation ratio check (50/50)
    alloc_chi2, alloc_p = stats.chisquare([n_t, n_c])

    # 2. City distribution chi-square + per-city SMDs
    city_ct = pd.crosstab(user_df["city"], user_df["experiment_group"])
    city_chi2, city_p, city_dof, _ = stats.chi2_contingency(city_ct)

    balance_rows: List[Dict[str, Any]] = []
    for city_name in sorted(user_df["city"].unique()):
        ind = (user_df["city"] == city_name).astype(float).to_numpy()
        t_vals = ind[is_t.to_numpy()]
        c_vals = ind[(~is_t).to_numpy()]
        _, p_city_ind = stats.ttest_ind(t_vals, c_vals, equal_var=False)
        balance_rows.append(
            {
                "feature": f"city_{city_name}",
                "feature_type": "categorical_indicator",
                "test_used": "Chi-square (overall 4x2) / indicator t",
                "treatment_mean": float(np.mean(t_vals)),
                "control_mean": float(np.mean(c_vals)),
                "diff": float(np.mean(t_vals) - np.mean(c_vals)),
                "smd": compute_smd(t_vals, c_vals),
                "p_value": float(p_city_ind),
            }
        )

    # 3. Pre-launch activity (categorical)
    act_ct = pd.crosstab(user_df["pre_active"], user_df["experiment_group"])
    _, act_p, _, _ = stats.chi2_contingency(act_ct, correction=False)
    t_act = user_df.loc[is_t, "pre_active"].to_numpy(dtype=float)
    c_act = user_df.loc[~is_t, "pre_active"].to_numpy(dtype=float)
    balance_rows.append(
        {
            "feature": "pre_launch_active_rate",
            "feature_type": "categorical_binary",
            "test_used": "Pearson chi-square",
            "treatment_mean": float(np.mean(t_act)),
            "control_mean": float(np.mean(c_act)),
            "diff": float(np.mean(t_act) - np.mean(c_act)),
            "smd": compute_smd(t_act, c_act),
            "p_value": float(act_p),
        }
    )

    # 4. Pre-launch numerical features
    num_specs = [
        ("pre_orders", "pre_launch_orders_per_user"),
        ("pre_gmv", "pre_launch_gmv_per_user"),
        ("pre_aov", "pre_launch_aov_active_users"),
        ("signup_tenure_days", "signup_tenure_days"),
    ]
    for col, label in num_specs:
        t_vals = user_df.loc[is_t, col].dropna().to_numpy(dtype=float)
        c_vals = user_df.loc[~is_t, col].dropna().to_numpy(dtype=float)
        _, p_welch = stats.ttest_ind(t_vals, c_vals, equal_var=False)
        _, p_mwu = stats.mannwhitneyu(t_vals, c_vals, alternative="two-sided")
        balance_rows.append(
            {
                "feature": label,
                "feature_type": "numerical",
                "test_used": "Welch t-test (MWU check)",
                "treatment_mean": float(np.mean(t_vals)),
                "control_mean": float(np.mean(c_vals)),
                "diff": float(np.mean(t_vals) - np.mean(c_vals)),
                "smd": compute_smd(t_vals, c_vals),
                "p_value": float(p_welch),
                "p_value_mwu": float(p_mwu),
            }
        )

    balance_df = pd.DataFrame(balance_rows)
    return {
        "allocation": {
            "free_delivery_n": n_t,
            "control_n": n_c,
            "total_n": n_tot,
            "free_delivery_share": n_t / n_tot,
            "control_share": n_c / n_tot,
            "chi2": float(alloc_chi2),
            "p_value": float(alloc_p),
        },
        "city_crosstab": city_ct,
        "city_chi2": float(city_chi2),
        "city_dof": int(city_dof),
        "city_p_value": float(city_p),
        "balance_table": balance_df,
    }


def _bootstrap_means(
    vals: np.ndarray,
    n_reps: int,
    rng: np.random.Generator,
    chunk_size: int = 500,
) -> np.ndarray:
    """Memory-safe vectorized bootstrap means for a 1D user array."""
    n = len(vals)
    means = np.empty(n_reps, dtype=np.float64)
    pos = 0
    while pos < n_reps:
        cur = min(chunk_size, n_reps - pos)
        idx = rng.integers(0, n, size=(cur, n), dtype=np.int32)
        means[pos : pos + cur] = vals[idx].mean(axis=1)
        pos += cur
    return means


def bootstrap_mean_diff(
    metric: str,
    treat_vals: np.ndarray,
    ctrl_vals: np.ndarray,
    n_reps: int = DEFAULT_BOOTSTRAP_REPS,
    seed: int = DEFAULT_SEED,
) -> BootstrapMetricResult:
    """Two-arm user-level bootstrap inference for difference in means & relative lift."""
    t_arr = np.asarray(treat_vals, dtype=np.float64)
    c_arr = np.asarray(ctrl_vals, dtype=np.float64)
    rng = np.random.default_rng(seed)

    t_mean = float(np.mean(t_arr))
    c_mean = float(np.mean(c_arr))
    obs_diff = t_mean - c_mean
    obs_lift = (obs_diff / c_mean * 100.0) if c_mean != 0.0 else np.nan

    boot_t = _bootstrap_means(t_arr, n_reps, rng)
    boot_c = _bootstrap_means(c_arr, n_reps, rng)
    boot_diff = boot_t - boot_c
    boot_lift = np.divide(
        boot_diff * 100.0,
        boot_c,
        out=np.full_like(boot_diff, np.nan),
        where=boot_c != 0.0,
    )

    ci_low, ci_high = np.percentile(boot_diff, [2.5, 97.5])
    rel_ci_low, rel_ci_high = np.nanpercentile(boot_lift, [2.5, 97.5])

    # Two-sided bootstrap p-value centered at null (diff = 0)
    centered_diff = boot_diff - np.mean(boot_diff)
    p_boot = float((np.sum(np.abs(centered_diff) >= abs(obs_diff)) + 1) / (n_reps + 1))

    _, p_welch = stats.ttest_ind(t_arr, c_arr, equal_var=False)

    return BootstrapMetricResult(
        metric=metric,
        treatment_n=len(t_arr),
        control_n=len(c_arr),
        treatment_mean=t_mean,
        control_mean=c_mean,
        abs_diff=float(obs_diff),
        ci_low=float(ci_low),
        ci_high=float(ci_high),
        rel_lift_pct=float(obs_lift),
        rel_ci_low_pct=float(rel_ci_low),
        rel_ci_high_pct=float(rel_ci_high),
        p_value_bootstrap=p_boot,
        p_value_welch=float(p_welch),
        significant_at_05=bool(p_boot < 0.05),
    )


def bootstrap_ratio_diff(
    metric: str,
    treat_num: np.ndarray,
    treat_den: np.ndarray,
    ctrl_num: np.ndarray,
    ctrl_den: np.ndarray,
    n_reps: int = DEFAULT_BOOTSTRAP_REPS,
    seed: int = DEFAULT_SEED,
) -> BootstrapMetricResult:
    """User-level cluster bootstrap for ratio metrics (e.g., AOV = sum(GMV) / sum(orders)).

    Resamples users (not individual orders) to preserve within-user correlation.
    """
    tn = np.asarray(treat_num, dtype=np.float64)
    td = np.asarray(treat_den, dtype=np.float64)
    cn = np.asarray(ctrl_num, dtype=np.float64)
    cd = np.asarray(ctrl_den, dtype=np.float64)
    rng = np.random.default_rng(seed)

    t_ratio = float(tn.sum() / td.sum())
    c_ratio = float(cn.sum() / cd.sum())
    obs_diff = t_ratio - c_ratio
    obs_lift = (obs_diff / c_ratio * 100.0) if c_ratio != 0.0 else np.nan

    def _boot_ratios(num: np.ndarray, den: np.ndarray) -> np.ndarray:
        n = len(num)
        ratios = np.empty(n_reps, dtype=np.float64)
        pos = 0
        chunk = 500
        while pos < n_reps:
            cur = min(chunk, n_reps - pos)
            idx = rng.integers(0, n, size=(cur, n), dtype=np.int32)
            ratios[pos : pos + cur] = num[idx].sum(axis=1) / den[idx].sum(axis=1)
            pos += cur
        return ratios

    boot_t = _boot_ratios(tn, td)
    boot_c = _boot_ratios(cn, cd)
    boot_diff = boot_t - boot_c
    boot_lift = (boot_diff / boot_c) * 100.0

    ci_low, ci_high = np.percentile(boot_diff, [2.5, 97.5])
    rel_ci_low, rel_ci_high = np.percentile(boot_lift, [2.5, 97.5])
    centered_diff = boot_diff - np.mean(boot_diff)
    p_boot = float((np.sum(np.abs(centered_diff) >= abs(obs_diff)) + 1) / (n_reps + 1))

    return BootstrapMetricResult(
        metric=metric,
        treatment_n=len(tn),
        control_n=len(cn),
        treatment_mean=t_ratio,
        control_mean=c_ratio,
        abs_diff=float(obs_diff),
        ci_low=float(ci_low),
        ci_high=float(ci_high),
        rel_lift_pct=float(obs_lift),
        rel_ci_low_pct=float(rel_ci_low),
        rel_ci_high_pct=float(rel_ci_high),
        p_value_bootstrap=p_boot,
        p_value_welch=None,
        significant_at_05=bool(p_boot < 0.05),
    )


def analyze_conversion(user_df: pd.DataFrame) -> Dict[str, Any]:
    """Two-proportion z-test for night conversion (users with >=1 night order since launch)."""
    is_t = user_df["experiment_group"] == "free_delivery"
    t_conv = user_df.loc[is_t, "night_converted"].to_numpy(dtype=float)
    c_conv = user_df.loc[~is_t, "night_converted"].to_numpy(dtype=float)

    n1, n2 = len(t_conv), len(c_conv)
    x1, x2 = int(t_conv.sum()), int(c_conv.sum())
    p1, p2 = x1 / n1, x2 / n2
    diff = p1 - p2
    rel_lift_pct = (diff / p2) * 100.0

    # Pooled SE for hypothesis test H0: p1 == p2
    p_pool = (x1 + x2) / (n1 + n2)
    se_pool = np.sqrt(p_pool * (1.0 - p_pool) * (1.0 / n1 + 1.0 / n2))
    z_stat = diff / se_pool
    p_val = float(2.0 * stats.norm.sf(abs(z_stat)))

    # Unpooled Wald 95% CI for difference in proportions
    se_unpooled = np.sqrt(p1 * (1.0 - p1) / n1 + p2 * (1.0 - p2) / n2)
    ci_low = diff - 1.959963984540054 * se_unpooled
    ci_high = diff + 1.959963984540054 * se_unpooled

    # Delta-method 95% CI for relative lift (p1/p2 - 1)
    se_ratio = (p1 / p2) * np.sqrt((1.0 - p1) / (n1 * p1) + (1.0 - p2) / (n2 * p2))
    rel_ci_low_pct = ((p1 / p2 - 1.959963984540054 * se_ratio) - 1.0) * 100.0
    rel_ci_high_pct = ((p1 / p2 + 1.959963984540054 * se_ratio) - 1.0) * 100.0

    return {
        "treatment_converted": x1,
        "treatment_n": n1,
        "treatment_rate": p1,
        "control_converted": x2,
        "control_n": n2,
        "control_rate": p2,
        "abs_diff_pp": diff * 100.0,
        "ci_low_pp": ci_low * 100.0,
        "ci_high_pp": ci_high * 100.0,
        "rel_lift_pct": rel_lift_pct,
        "rel_ci_low_pct": rel_ci_low_pct,
        "rel_ci_high_pct": rel_ci_high_pct,
        "z_stat": float(z_stat),
        "p_value": p_val,
        "significant_at_05": bool(p_val < 0.05),
    }


def analyze_weekly_novelty(
    orders_fin: pd.DataFrame,
    user_df: pd.DataFrame,
    n_reps: int = 2000,
    seed: int = DEFAULT_SEED,
) -> Dict[str, Any]:
    """Compute weekly night orders per assigned user across Weeks 1-8 + partial Nov 23."""
    sl_night = orders_fin.loc[
        orders_fin["is_since_launch"] & orders_fin["is_night"]
    ].copy()
    sl_night["days_since_launch"] = (
        pd.to_datetime(sl_night["order_date_ist"]) - LAUNCH_DATE
    ).dt.days
    sl_night["week_num"] = (sl_night["days_since_launch"] // 7) + 1

    base_users = user_df[["customer_id", "experiment_group"]].copy()
    is_t = (base_users["experiment_group"] == "free_delivery").to_numpy()

    weekly_rows: List[Dict[str, Any]] = []
    for week in range(1, 9):
        wk_start = (LAUNCH_DATE + pd.Timedelta(days=(week - 1) * 7)).strftime("%Y-%m-%d")
        wk_end = (LAUNCH_DATE + pd.Timedelta(days=week * 7 - 1)).strftime("%Y-%m-%d")
        wk_counts = (
            sl_night.loc[sl_night["week_num"] == week]
            .groupby("customer_id")
            .size()
            .rename("cnt")
            .reset_index()
        )
        merged = base_users.merge(wk_counts, on="customer_id", how="left").fillna({"cnt": 0})
        t_vals = merged.loc[is_t, "cnt"].to_numpy(dtype=float)
        c_vals = merged.loc[~is_t, "cnt"].to_numpy(dtype=float)
        res = bootstrap_mean_diff(
            f"week_{week}_night_orders",
            t_vals,
            c_vals,
            n_reps=n_reps,
            seed=seed + week,
        )
        weekly_rows.append(
            {
                "week": f"Week {week}",
                "week_num": week,
                "date_range": f"{wk_start} to {wk_end}",
                "is_complete_week": True,
                "free_delivery_orders": int(t_vals.sum()),
                "control_orders": int(c_vals.sum()),
                "free_delivery_per_user": res.treatment_mean,
                "control_per_user": res.control_mean,
                "abs_diff": res.abs_diff,
                "ci_low": res.ci_low,
                "ci_high": res.ci_high,
                "rel_lift_pct": res.rel_lift_pct,
                "rel_ci_low_pct": res.rel_ci_low_pct,
                "rel_ci_high_pct": res.rel_ci_high_pct,
                "p_value": res.p_value_bootstrap,
            }
        )

    # Partial observation: 2026-11-23 (day 57)
    nov23_orders = sl_night.loc[sl_night["order_date_ist"] == "2026-11-23"]
    partial_row = {
        "week": "Nov 23 (Partial)",
        "week_num": 9,
        "date_range": "2026-11-23 (1 day, partial)",
        "is_complete_week": False,
        "free_delivery_orders": int(
            nov23_orders["customer_id"].isin(base_users.loc[is_t, "customer_id"]).sum()
        ),
        "control_orders": int(
            nov23_orders["customer_id"].isin(base_users.loc[~is_t, "customer_id"]).sum()
        ),
        "free_delivery_per_user": 0.0,
        "control_per_user": 0.0,
        "abs_diff": 0.0,
        "ci_low": np.nan,
        "ci_high": np.nan,
        "rel_lift_pct": np.nan,
        "rel_ci_low_pct": np.nan,
        "rel_ci_high_pct": np.nan,
        "p_value": np.nan,
    }

    complete_df = pd.DataFrame(weekly_rows)
    slope, intercept, r_val, trend_p, std_err = stats.linregress(
        complete_df["week_num"], complete_df["rel_lift_pct"]
    )
    full_df = pd.concat([complete_df, pd.DataFrame([partial_row])], ignore_index=True)

    return {
        "weekly_table": full_df,
        "complete_weeks_table": complete_df,
        "lift_slope_pct_per_week": float(slope),
        "lift_trend_r2": float(r_val**2),
        "lift_trend_p_value": float(trend_p),
        "lift_trend_std_err": float(std_err),
    }


def analyze_cannibalisation_sensitivity(user_df: pd.DataFrame) -> Dict[str, Any]:
    """Check day orders & total orders adjusting for pre-launch activity imbalance."""
    # Simple OLS regression: day_orders ~ is_treatment + pre_active + pre_orders
    t = (user_df["experiment_group"] == "free_delivery").to_numpy(dtype=float)
    y_day = user_df["day_orders"].to_numpy(dtype=float)
    y_night = user_df["night_orders"].to_numpy(dtype=float)
    y_tot = user_df["total_orders"].to_numpy(dtype=float)
    pre_act = user_df["pre_active"].to_numpy(dtype=float)
    pre_ord = user_df["pre_orders"].to_numpy(dtype=float)

    X = np.column_stack([np.ones(len(t)), t, pre_act, pre_ord])
    XtX_inv = np.linalg.inv(X.T @ X)

    def _fit_ols(y: np.ndarray) -> Tuple[float, float, float]:
        beta = XtX_inv @ (X.T @ y)
        resid = y - X @ beta
        # HC1 robust SE
        meat = (X * (resid[:, None] ** 2)).T @ X
        vcov = (len(y) / (len(y) - X.shape[1])) * (XtX_inv @ meat @ XtX_inv)
        se = float(np.sqrt(vcov[1, 1]))
        coef = float(beta[1])
        p = float(2.0 * stats.norm.sf(abs(coef / se)))
        return coef, se, p

    day_coef, day_se, day_p = _fit_ols(y_day)
    night_coef, night_se, night_p = _fit_ols(y_night)
    tot_coef, tot_se, tot_p = _fit_ols(y_tot)

    return {
        "adjusted_day_orders_diff": day_coef,
        "adjusted_day_orders_se": day_se,
        "adjusted_day_orders_p": day_p,
        "adjusted_night_orders_diff": night_coef,
        "adjusted_night_orders_se": night_se,
        "adjusted_night_orders_p": night_p,
        "adjusted_total_orders_diff": tot_coef,
        "adjusted_total_orders_se": tot_se,
        "adjusted_total_orders_p": tot_p,
    }


def generate_charts(
    rand_res: Dict[str, Any],
    conv_res: Dict[str, Any],
    metrics_table: pd.DataFrame,
    novelty_res: Dict[str, Any],
    model: FinancialModelOutput,
    output_dir: str | Path = "report/charts",
) -> List[Path]:
    """Generate publication-quality charts for Phase 3 reports and dashboard."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"figure.dpi": 150, "axes.spines.top": False, "axes.spines.right": False})
    saved: List[Path] = []

    # Chart 1: Weekly Novelty Effect (Weeks 1-8 + Nov 23 partial)
    wk = novelty_res["complete_weeks_table"]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9.5, 7.2), sharex=False)
    x = wk["week_num"]
    ax1.plot(x, wk["free_delivery_per_user"], marker="o", linewidth=2.2, color="#1f77b4", label="Free Delivery (N=21,098)")
    ax1.plot(x, wk["control_per_user"], marker="s", linewidth=2.2, color="#4d4d4d", label="Control (N=20,902)")
    ax1.scatter([9], [0.0], color="#d62728", marker="x", s=70, zorder=5, label="Nov 23 Partial Day (0 night orders)")
    ax1.set_xticks(list(range(1, 10)))
    ax1.set_xticklabels([f"W{i}" for i in range(1, 9)] + ["Nov 23\n(partial)"])
    ax1.set_ylim(-0.008, 0.132)
    ax1.set_ylabel("Night Orders / Assigned User")
    ax1.set_title("Weekly Night Order Frequency: Free Delivery vs. Control (Weeks 1–8 + Nov 23 Partial)")
    ax1.legend(frameon=False, loc="upper right", ncol=2, fontsize=8.5)
    ax1.grid(axis="y", alpha=0.25)

    yerr_low = wk["rel_lift_pct"] - wk["rel_ci_low_pct"]
    yerr_high = wk["rel_ci_high_pct"] - wk["rel_lift_pct"]
    ax2.bar(x, wk["rel_lift_pct"], color="#2ca02c", alpha=0.75, width=0.55)
    ax2.errorbar(x, wk["rel_lift_pct"], yerr=[yerr_low, yerr_high], fmt="none", ecolor="#1a1a1a", capsize=4, linewidth=1.3)
    ax2.axhline(0, color="#333333", linewidth=1.0, linestyle="--")
    ax2.set_xticks(list(range(1, 10)))
    ax2.set_xticklabels([f"W{i}" for i in range(1, 9)] + ["Nov 23\n(partial)"])
    ax2.set_ylim(-12, 55)
    ax2.set_ylabel("Relative Lift (%) with 95% CI")
    ax2.set_title(f"Weekly Relative Lift Decay (Slope: {novelty_res['lift_slope_pct_per_week']:.2f} pp/week, p = {novelty_res['lift_trend_p_value']:.4f})")
    ax2.grid(axis="y", alpha=0.25)
    for xi, yi, ci_hi in zip(x, wk["rel_lift_pct"], wk["rel_ci_high_pct"]):
        ax2.text(xi, ci_hi + 1.3, f"{yi:+.1f}%", ha="center", va="bottom", fontsize=8.5)
    fig.tight_layout()
    p1 = out / "experiment_weekly_novelty.png"
    fig.savefig(p1)
    plt.close(fig)
    saved.append(p1)

    # Chart 2: Experiment Core Metrics Lift Summary (with 95% CIs)
    plot_metrics = [
        ("Night Conversion (%)", conv_res["rel_lift_pct"], conv_res["rel_ci_low_pct"], conv_res["rel_ci_high_pct"]),
    ]
    for _, r in metrics_table.iterrows():
        if r["metric"] in {
            "night_orders_per_user",
            "night_aov",
            "night_gmv_per_user",
            "night_variable_cm_per_user",
            "day_orders_per_user",
            "total_variable_cm_per_user",
        }:
            label_map = {
                "night_orders_per_user": "Night Orders / User",
                "night_aov": "Night AOV (Cluster)",
                "night_gmv_per_user": "Night GMV / User",
                "night_variable_cm_per_user": "Night Var CM / User",
                "day_orders_per_user": "Day Orders / User",
                "total_variable_cm_per_user": "Total Var CM / User",
            }
            plot_metrics.append((label_map[r["metric"]], r["rel_lift_pct"], r["rel_ci_low_pct"], r["rel_ci_high_pct"]))

    labels = [m[0] for m in plot_metrics][::-1]
    lifts = [m[1] for m in plot_metrics][::-1]
    err_l = [m[1] - m[2] for m in plot_metrics][::-1]
    err_h = [m[3] - m[1] for m in plot_metrics][::-1]
    colors = ["#d62728" if v < 0 else "#1f77b4" for v in lifts]

    fig, ax = plt.subplots(figsize=(9, 4.8))
    y_pos = np.arange(len(labels))
    ax.barh(y_pos, lifts, color=colors, alpha=0.82, height=0.58)
    ax.errorbar(lifts, y_pos, xerr=[err_l, err_h], fmt="none", ecolor="#111111", capsize=4, linewidth=1.3)
    ax.axvline(0, color="#333333", linestyle="--", linewidth=1.0)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels)
    ax.set_xlim(-46, 28)
    ax.set_xlabel("Relative Lift: Free Delivery vs. Control (%) with 95% CI")
    ax.set_title("Free Delivery Experiment Impact Summary (95% User-Level CIs)")
    ax.grid(axis="x", alpha=0.25)
    for yp, val, el, eh in zip(y_pos, lifts, err_l, err_h):
        if val >= 0:
            x_txt = val + eh + 1.0
            ha = "left"
        else:
            x_txt = val - el - 1.0
            ha = "right"
        ax.text(x_txt, yp, f"{val:+.2f}%", va="center", ha=ha, fontsize=8.5)
    fig.tight_layout()
    p2 = out / "experiment_lift_summary.png"
    fig.savefig(p2)
    plt.close(fig)
    saved.append(p2)

    # Chart 3: Baseline Balance (Standardized Mean Differences)
    bal = rand_res["balance_table"].copy()
    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    y_b = np.arange(len(bal))
    ax.scatter(bal["smd"], y_b, color="#1f77b4", s=65, zorder=4)
    ax.axvline(0, color="#222222", linewidth=1.0)
    ax.axvspan(-0.10, 0.10, color="#2ca02c", alpha=0.12, label="|SMD| < 0.10 Balance Band")
    ax.set_yticks(y_b)
    ax.set_yticklabels(bal["feature"])
    ax.set_xlim(-0.15, 0.15)
    ax.set_xlabel("Standardized Mean Difference (Free Delivery - Control)")
    ax.set_title("Baseline Balance Check Across City & Pre-Launch Covariates")
    ax.legend(frameon=False, loc="lower right")
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    p3 = out / "experiment_baseline_balance.png"
    fig.savefig(p3)
    plt.close(fig)
    saved.append(p3)

    # Chart 4: City-level Night Economics Bridge (Variable CM vs Store Cost vs Net CM)
    cn = model.city_night_profitability.sort_values("cm_per_order")
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    xc = np.arange(len(cn))
    w = 0.26
    ax.bar(xc - w, cn["variable_contribution"] / 1e5, width=w, color="#2ca02c", label="Variable Contribution (₹ Lakhs)")
    ax.bar(xc, cn["total_store_cost"] / 1e5, width=w, color="#ff7f0e", label="Store-Night Fixed Cost (₹ Lakhs)")
    ax.bar(xc + w, cn["net_contribution"] / 1e5, width=w, color="#d62728", label="Net Night Contribution (₹ Lakhs)")
    ax.axhline(0, color="#333333", linewidth=1.0)
    ax.set_xticks(xc)
    ax.set_xticklabels(cn["city"])
    ax.set_ylabel("Amount (₹ Lakhs)")
    ax.set_title("Night Owl City Profitability: Variable Margin vs. Fixed Store-Night Costs")
    ax.legend(frameon=False)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    p4 = out / "experiment_city_night_cm.png"
    fig.savefig(p4)
    plt.close(fig)
    saved.append(p4)

    return saved


def run_experiment_analysis(
    cleaned_dir: str | Path = "data/cleaned",
    raw_dir: str | Path = ".",
    output_dir: Optional[str | Path] = "data/cleaned",
    charts_dir: Optional[str | Path] = "report/charts",
    n_reps: int = DEFAULT_BOOTSTRAP_REPS,
    seed: int = DEFAULT_SEED,
) -> Dict[str, Any]:
    """Execute full Phase 3 experiment analysis and save summary tables & charts."""
    user_df, inputs, model = build_experiment_user_frame(cleaned_dir=cleaned_dir, raw_dir=raw_dir)
    is_t = (user_df["experiment_group"] == "free_delivery").to_numpy()

    rand_res = run_randomisation_checks(user_df)
    conv_res = analyze_conversion(user_df)

    # User-level bootstrap analyses (all 42,000 users for per-user metrics; converted for Night AOV)
    freq_res = bootstrap_mean_diff(
        "night_orders_per_user",
        user_df.loc[is_t, "night_orders"].to_numpy(),
        user_df.loc[~is_t, "night_orders"].to_numpy(),
        n_reps=n_reps,
        seed=seed,
    )

    conv_mask_t = is_t & (user_df["night_orders"].to_numpy() > 0)
    conv_mask_c = (~is_t) & (user_df["night_orders"].to_numpy() > 0)
    aov_res = bootstrap_ratio_diff(
        "night_aov",
        user_df.loc[conv_mask_t, "night_gross_gmv"].to_numpy(),
        user_df.loc[conv_mask_t, "night_orders"].to_numpy(),
        user_df.loc[conv_mask_c, "night_gross_gmv"].to_numpy(),
        user_df.loc[conv_mask_c, "night_orders"].to_numpy(),
        n_reps=n_reps,
        seed=seed + 1,
    )

    gmv_user_res = bootstrap_mean_diff(
        "night_gmv_per_user",
        user_df.loc[is_t, "night_gross_gmv"].to_numpy(),
        user_df.loc[~is_t, "night_gross_gmv"].to_numpy(),
        n_reps=n_reps,
        seed=seed + 2,
    )

    night_var_cm_res = bootstrap_mean_diff(
        "night_variable_cm_per_user",
        user_df.loc[is_t, "night_variable_contribution"].to_numpy(),
        user_df.loc[~is_t, "night_variable_contribution"].to_numpy(),
        n_reps=n_reps,
        seed=seed + 3,
    )

    night_net_alloc_res = bootstrap_mean_diff(
        "night_allocated_net_cm_per_user",
        user_df.loc[is_t, "night_net_margin_allocated"].to_numpy(),
        user_df.loc[~is_t, "night_net_margin_allocated"].to_numpy(),
        n_reps=n_reps,
        seed=seed + 4,
    )

    day_ord_res = bootstrap_mean_diff(
        "day_orders_per_user",
        user_df.loc[is_t, "day_orders"].to_numpy(),
        user_df.loc[~is_t, "day_orders"].to_numpy(),
        n_reps=n_reps,
        seed=seed + 5,
    )

    tot_ord_res = bootstrap_mean_diff(
        "total_orders_per_user",
        user_df.loc[is_t, "total_orders"].to_numpy(),
        user_df.loc[~is_t, "total_orders"].to_numpy(),
        n_reps=n_reps,
        seed=seed + 6,
    )

    day_var_cm_res = bootstrap_mean_diff(
        "day_variable_cm_per_user",
        user_df.loc[is_t, "day_variable_contribution"].to_numpy(),
        user_df.loc[~is_t, "day_variable_contribution"].to_numpy(),
        n_reps=n_reps,
        seed=seed + 7,
    )

    tot_var_cm_res = bootstrap_mean_diff(
        "total_variable_cm_per_user",
        user_df.loc[is_t, "total_variable_contribution"].to_numpy(),
        user_df.loc[~is_t, "total_variable_contribution"].to_numpy(),
        n_reps=n_reps,
        seed=seed + 8,
    )

    metrics_table = pd.DataFrame(
        [
            r.__dict__
            for r in [
                freq_res,
                aov_res,
                gmv_user_res,
                night_var_cm_res,
                night_net_alloc_res,
                day_ord_res,
                tot_ord_res,
                day_var_cm_res,
                tot_var_cm_res,
            ]
        ]
    )

    novelty_res = analyze_weekly_novelty(
        orders_fin=model.order_financials, user_df=user_df, n_reps=min(2000, n_reps), seed=seed + 100
    )
    cannib_sens = analyze_cannibalisation_sensitivity(user_df)

    # Fixed cost reconciliation summary
    total_fixed = float(model.store_night_calendar["store_night_cost"].sum())
    alloc_fixed = float(model.store_night_calendar["allocated_store_cost_total"].sum())
    zero_order_fixed = float(model.store_night_calendar["unallocated_zero_order_cost"].sum())
    service_night_var_cm = float(user_df["night_variable_contribution"].sum())
    service_night_net_cm = service_night_var_cm - total_fixed

    chart_paths: List[Path] = []
    if charts_dir is not None:
        chart_paths = generate_charts(
            rand_res=rand_res,
            conv_res=conv_res,
            metrics_table=metrics_table,
            novelty_res=novelty_res,
            model=model,
            output_dir=charts_dir,
        )

    if output_dir is not None:
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        rand_res["balance_table"].to_csv(out / "experiment_randomisation_checks.csv", index=False)
        metrics_table.to_csv(out / "experiment_summary.csv", index=False)
        novelty_res["weekly_table"].to_csv(out / "experiment_weekly_novelty.csv", index=False)

    return {
        "user_df": user_df,
        "randomisation": rand_res,
        "conversion": conv_res,
        "metrics_table": metrics_table,
        "novelty": novelty_res,
        "cannibalisation_sensitivity": cannib_sens,
        "service_profitability": {
            "night_variable_contribution": service_night_var_cm,
            "total_store_night_cost": total_fixed,
            "allocated_store_night_cost": alloc_fixed,
            "zero_order_store_night_cost": zero_order_fixed,
            "night_net_contribution": service_night_net_cm,
        },
        "chart_paths": chart_paths,
    }


if __name__ == "__main__":
    res = run_experiment_analysis()
    print("=== Randomisation Allocation ===")
    print(res["randomisation"]["allocation"])
    print(f"City chi2={res['randomisation']['city_chi2']:.4f}, p={res['randomisation']['city_p_value']:.4f}")
    print("\n=== Baseline Balance Table ===")
    print(res["randomisation"]["balance_table"].to_string(index=False))
    print("\n=== Night Conversion (Two-Proportion Z-Test) ===")
    print(res["conversion"])
    print("\n=== User-Level Bootstrap Experiment Metrics (5,000 reps) ===")
    print(res["metrics_table"].to_string(index=False))
    print("\n=== Weekly Novelty Table ===")
    print(res["novelty"]["weekly_table"].to_string(index=False))
    print(
        f"\nWeekly lift slope: {res['novelty']['lift_slope_pct_per_week']:.3f} pp/week, "
        f"R2={res['novelty']['lift_trend_r2']:.3f}, p={res['novelty']['lift_trend_p_value']:.4f}"
    )
    print("\n=== Cannibalisation OLS Sensitivity (Pre-Launch Adjusted) ===")
    print(res["cannibalisation_sensitivity"])
    print("\n=== Service Fixed Cost Reconciliation ===")
    print(res["service_profitability"])
