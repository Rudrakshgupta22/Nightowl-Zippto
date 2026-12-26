"""Financial calculation engine and store-night cost allocation for Phase 2.

All calculations operate on the cleaned tables in `data/cleaned/` and the
dimension/cost files in the project root without modifying raw source files.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import numpy as np
import pandas as pd

LAUNCH_DATE_IST = "2026-09-28"
DATASET_END_DATE_IST = "2026-11-23"

HOUR_BAND_ORDER = [
    "00:00-01:59",
    "02:00-03:59",
    "04:00-11:59",
    "12:00-17:59",
    "18:00-23:59",
]


@dataclass(frozen=True)
class Phase2Inputs:
    """Cleaned tables and cost/dimension inputs for Phase 2."""

    orders_delivered: pd.DataFrame
    refund_transactions: pd.DataFrame
    cleaning_audit: pd.DataFrame
    customers: pd.DataFrame
    stores: pd.DataFrame
    riders: pd.DataFrame
    experiment_assignment: pd.DataFrame
    cost_rider_by_hour: pd.DataFrame
    cost_sheet: Dict[str, Any]


@dataclass(frozen=True)
class FinancialModelOutput:
    """Outputs of the Phase 2 financial calculation engine."""

    order_financials: pd.DataFrame
    store_night_calendar: pd.DataFrame
    night_vs_day: pd.DataFrame
    city_night_profitability: pd.DataFrame
    city_overall_since_launch: pd.DataFrame
    hour_band_profitability: pd.DataFrame
    store_night_summary: pd.DataFrame
    user_experiment_metrics: pd.DataFrame


def assign_hour_band(hour: int) -> str:
    """Map an IST hour (0-23) to its analytical hour band."""
    if 0 <= hour <= 1:
        return "00:00-01:59"
    if 2 <= hour <= 3:
        return "02:00-03:59"
    if 4 <= hour <= 11:
        return "04:00-11:59"
    if 12 <= hour <= 17:
        return "12:00-17:59"
    if 18 <= hour <= 23:
        return "18:00-23:59"
    raise ValueError(f"Invalid IST hour: {hour}")


def load_phase2_inputs(
    cleaned_dir: str | Path = "data/cleaned",
    raw_dir: str | Path = ".",
) -> Phase2Inputs:
    """Load cleaned Phase 1 outputs and raw dimension/cost tables."""
    c_path = Path(cleaned_dir)
    r_path = Path(raw_dir)

    orders_delivered = pd.read_csv(
        c_path / "orders_delivered.csv",
        dtype={
            "order_id": "string",
            "customer_id": "string",
            "store_id": "string",
            "rider_id": "string",
            "city": "string",
            "order_date_ist": "string",
            "promo_code": "string",
        },
        parse_dates=["created_at_ist"],
    )
    refund_transactions = pd.read_csv(
        c_path / "refund_transactions.csv",
        dtype={
            "order_id": "string",
            "parent_order_id": "string",
            "parent_city": "string",
            "parent_order_date_ist": "string",
        },
    )
    cleaning_audit = pd.read_csv(c_path / "cleaning_audit.csv")

    customers = pd.read_csv(
        r_path / "customers.csv",
        dtype={"customer_id": "string", "city": "string", "signup_date": "string"},
    )
    stores = pd.read_csv(
        r_path / "stores.csv",
        dtype={"store_id": "string", "city": "string", "night_enabled": "bool"},
    )
    riders = pd.read_csv(
        r_path / "riders.csv",
        dtype={"rider_id": "string", "city": "string"},
    )
    experiment_assignment = pd.read_csv(
        r_path / "experiment_assignment.csv",
        dtype={"customer_id": "string", "experiment_group": "string", "assigned_at": "string"},
    )
    cost_rider_by_hour = pd.read_csv(
        r_path / "cost_rider_by_hour.csv",
        dtype={"hour": "int64", "rider_cost_per_order": "float64"},
    )
    with (r_path / "cost_sheet.json").open("r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    return Phase2Inputs(
        orders_delivered=orders_delivered,
        refund_transactions=refund_transactions,
        cleaning_audit=cleaning_audit,
        customers=customers,
        stores=stores,
        riders=riders,
        experiment_assignment=experiment_assignment,
        cost_rider_by_hour=cost_rider_by_hour,
        cost_sheet=cost_sheet,
    )


def validate_refund_monetary_fields(refunds: pd.DataFrame) -> None:
    """Validate monetary fields on refund rows before applying 22% goods reversal.

    Checks that refund GMV is strictly negative and refund discount/delivery_fee
    are zero so there is no ambiguity in reversing only goods margin.
    """
    if (refunds["gmv"] >= 0).any():
        raise ValueError("Found non-negative GMV in refund_transactions.")
    if (refunds["discount"] != 0.0).any():
        raise ValueError("Found non-zero discount in refund_transactions.")
    if (refunds["delivery_fee"] != 0.0).any():
        raise ValueError("Found non-zero delivery_fee in refund_transactions.")


def build_order_financials(
    orders_delivered: pd.DataFrame,
    refund_transactions: pd.DataFrame,
    cost_rider_by_hour: pd.DataFrame,
    cost_sheet: Dict[str, Any],
) -> pd.DataFrame:
    """Compute order-level net GMV, revenue, variable costs, and variable contribution.

    Calculation steps:
        1. Link deduplicated refund GMV (`refund_gmv <= 0`) to each parent delivered order.
        2. `net_gmv = gmv + refund_gmv`.
        3. `gross_goods_contribution = gross_margin * (gmv - discount)`.
        4. `refund_goods_reversal = gross_margin * refund_gmv` (negative reversal of 22% margin).
        5. `net_revenue = gross_goods_contribution + refund_goods_reversal + delivery_fee`.
        6. Join `rider_cost` by `order_hour_ist` and assign `packaging_cost` per delivered order.
        7. `variable_contribution = net_revenue - rider_cost - packaging_cost`.
    """
    validate_refund_monetary_fields(refund_transactions)

    gm_rate = float(cost_sheet["gross_margin_on_goods"])
    pkg_cost = float(cost_sheet["packaging_cost_per_order"])

    refund_agg = (
        refund_transactions.groupby("parent_order_id", as_index=False)["gmv"]
        .sum()
        .rename(columns={"parent_order_id": "order_id", "gmv": "refund_gmv"})
    )

    df = orders_delivered.merge(refund_agg, on="order_id", how="left")
    df["refund_gmv"] = df["refund_gmv"].fillna(0.0)
    df["net_gmv"] = df["gmv"] + df["refund_gmv"]

    df["gross_goods_contribution"] = gm_rate * (df["gmv"] - df["discount"])
    df["refund_goods_reversal"] = gm_rate * df["refund_gmv"]
    df["net_goods_contribution"] = (
        df["gross_goods_contribution"] + df["refund_goods_reversal"]
    )
    df["net_revenue"] = df["net_goods_contribution"] + df["delivery_fee"]

    rider_lookup = cost_rider_by_hour.rename(
        columns={"hour": "order_hour_ist", "rider_cost_per_order": "rider_cost"}
    )
    df = df.merge(rider_lookup, on="order_hour_ist", how="left")
    if df["rider_cost"].isna().any():
        raise ValueError("Missing rider_cost for one or more order_hour_ist values.")

    df["packaging_cost"] = pkg_cost
    df["variable_contribution"] = (
        df["net_revenue"] - df["rider_cost"] - df["packaging_cost"]
    )
    df["hour_band"] = df["order_hour_ist"].map(assign_hour_band)
    return df


def compute_breakeven_orders(
    fixed_cost: float,
    var_cm_per_order: float,
) -> Tuple[Optional[float], bool]:
    """Compute break-even orders per store-night using variable contribution per order.

    Returns (breakeven_orders, True) when `var_cm_per_order > 0`, else (None, False).
    """
    if pd.isna(var_cm_per_order) or var_cm_per_order <= 0:
        return None, False
    return float(fixed_cost / var_cm_per_order), True


def build_store_night_calendar(
    order_financials: pd.DataFrame,
    stores: pd.DataFrame,
    cost_sheet: Dict[str, Any],
    start_date: str = LAUNCH_DATE_IST,
    end_date: str = DATASET_END_DATE_IST,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Build complete store-night calendar (16 night stores x 57 nights = 912 records)
    and allocate store-night operating costs to delivered night orders.

    Args:
        order_financials: Enriched delivered orders DataFrame.
        stores: Stores dimension table (`store_id`, `city`, `night_enabled`).
        cost_sheet: Cost parameters dict.
        start_date: Inclusive launch date (`2026-09-28`).
        end_date: Inclusive dataset end date (`2026-11-23`).

    Returns:
        (store_night_calendar, order_financials_with_allocated_store_cost)
    """
    fixed_night_cost = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    night_stores = stores.loc[stores["night_enabled"], ["store_id", "city"]].copy()

    date_spine = pd.DataFrame(
        {"order_date_ist": pd.date_range(start_date, end_date, freq="D").strftime("%Y-%m-%d")}
    )
    calendar = (
        night_stores.assign(_k=1)
        .merge(date_spine.assign(_k=1), on="_k")
        .drop(columns="_k")
        .sort_values(["order_date_ist", "store_id"])
        .reset_index(drop=True)
    )

    night_orders = order_financials.loc[
        order_financials["is_since_launch"] & order_financials["is_night"]
    ].copy()

    non_enabled_night = set(night_orders["store_id"]) - set(night_stores["store_id"])
    if non_enabled_night:
        raise ValueError(f"Night orders found in non-night-enabled stores: {non_enabled_night}")

    sn_agg = (
        night_orders.groupby(["store_id", "order_date_ist"], as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            gross_gmv=("gmv", "sum"),
            refund_gmv=("refund_gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            discounts=("discount", "sum"),
            delivery_fees=("delivery_fee", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            variable_contribution=("variable_contribution", "sum"),
        )
    )

    calendar = calendar.merge(sn_agg, on=["store_id", "order_date_ist"], how="left")
    fill_zero_cols = [
        "night_orders",
        "gross_gmv",
        "refund_gmv",
        "net_gmv",
        "discounts",
        "delivery_fees",
        "net_revenue",
        "rider_cost",
        "packaging_cost",
        "variable_contribution",
    ]
    for col in fill_zero_cols:
        calendar[col] = calendar[col].fillna(0.0)
    calendar["night_orders"] = calendar["night_orders"].astype("int64")

    calendar["store_night_cost"] = fixed_night_cost
    calendar["is_zero_order_night"] = calendar["night_orders"] == 0
    calendar["allocated_cost_per_order"] = np.where(
        calendar["night_orders"] > 0,
        calendar["store_night_cost"] / calendar["night_orders"],
        0.0,
    )
    calendar["allocated_store_cost_total"] = np.where(
        calendar["night_orders"] > 0, calendar["store_night_cost"], 0.0
    )
    calendar["unallocated_zero_order_cost"] = np.where(
        calendar["night_orders"] == 0, calendar["store_night_cost"], 0.0
    )
    calendar["net_contribution"] = (
        calendar["variable_contribution"] - calendar["store_night_cost"]
    )
    calendar["var_cm_per_order"] = np.where(
        calendar["night_orders"] > 0,
        calendar["variable_contribution"] / calendar["night_orders"],
        0.0,
    )
    be_results = calendar["var_cm_per_order"].apply(
        lambda v: compute_breakeven_orders(fixed_night_cost, v)
    )
    calendar["breakeven_orders"] = [r[0] for r in be_results]
    calendar["breakeven_feasible"] = [r[1] for r in be_results]

    # Allocate store-night cost back to individual night orders since launch
    alloc_map = calendar.loc[
        calendar["night_orders"] > 0,
        ["store_id", "order_date_ist", "allocated_cost_per_order"],
    ].rename(columns={"allocated_cost_per_order": "allocated_store_cost"})

    orders_out = order_financials.merge(
        alloc_map, on=["store_id", "order_date_ist"], how="left"
    )
    # Only night orders since launch receive allocated night store cost
    is_night_sl = orders_out["is_since_launch"] & orders_out["is_night"]
    orders_out["allocated_store_cost"] = np.where(
        is_night_sl, orders_out["allocated_store_cost"].fillna(0.0), 0.0
    )
    orders_out["contribution_after_store_cost"] = (
        orders_out["variable_contribution"] - orders_out["allocated_store_cost"]
    )

    return calendar, orders_out


def summarize_profitability(
    orders_alloc: pd.DataFrame,
    calendar: pd.DataFrame,
) -> Dict[str, pd.DataFrame]:
    """Build reconciled profitability tables by segment, city, hour band, and store."""
    sl = orders_alloc.loc[orders_alloc["is_since_launch"]].copy()
    total_fixed_store_cost = float(calendar["store_night_cost"].sum())
    zero_order_fixed_cost = float(calendar["unallocated_zero_order_cost"].sum())

    # 1. Night vs Day since launch
    seg_rows = []
    for is_night_flag, label in [(True, "Night (00:00-03:59 IST)"), (False, "Day (04:00-23:59 IST)")]:
        sub = sl.loc[sl["is_night"] == is_night_flag]
        n_orders = int(len(sub))
        fixed_cost = total_fixed_store_cost if is_night_flag else 0.0
        alloc_cost = float(sub["allocated_store_cost"].sum())
        unalloc_cost = fixed_cost - alloc_cost
        var_cm = float(sub["variable_contribution"].sum())
        net_cm = var_cm - fixed_cost
        seg_rows.append(
            {
                "segment": label,
                "orders": n_orders,
                "gross_gmv": float(sub["gmv"].sum()),
                "refund_gmv": float(sub["refund_gmv"].sum()),
                "net_gmv": float(sub["net_gmv"].sum()),
                "discounts": float(sub["discount"].sum()),
                "delivery_fees": float(sub["delivery_fee"].sum()),
                "net_revenue": float(sub["net_revenue"].sum()),
                "rider_cost": float(sub["rider_cost"].sum()),
                "packaging_cost": float(sub["packaging_cost"].sum()),
                "variable_contribution": var_cm,
                "var_cm_per_order": var_cm / n_orders,
                "allocated_store_cost": alloc_cost,
                "zero_order_store_cost": unalloc_cost,
                "total_store_cost": fixed_cost,
                "net_contribution": net_cm,
                "cm_per_order": net_cm / n_orders,
            }
        )
    night_vs_day = pd.DataFrame(seg_rows)

    # 2. City-level Night profitability (includes all 228 store-nights per city)
    city_orders = (
        sl.loc[sl["is_night"]]
        .groupby("city", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            gross_gmv=("gmv", "sum"),
            refund_gmv=("refund_gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            discounts=("discount", "sum"),
            delivery_fees=("delivery_fee", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            variable_contribution=("variable_contribution", "sum"),
            allocated_store_cost=("allocated_store_cost", "sum"),
        )
    )
    city_cal = (
        calendar.groupby("city", as_index=False)
        .agg(
            store_nights=("store_night_cost", "count"),
            zero_order_store_nights=("is_zero_order_night", "sum"),
            total_store_cost=("store_night_cost", "sum"),
            zero_order_store_cost=("unallocated_zero_order_cost", "sum"),
        )
    )
    city_night = city_orders.merge(city_cal, on="city", how="left")
    city_night["var_cm_per_order"] = (
        city_night["variable_contribution"] / city_night["night_orders"]
    )
    city_night["net_contribution"] = (
        city_night["variable_contribution"] - city_night["total_store_cost"]
    )
    city_night["cm_per_order"] = city_night["net_contribution"] / city_night["night_orders"]
    city_night["breakeven_orders_per_store_night"] = (
        2300.0 / city_night["var_cm_per_order"]
    )
    city_night["actual_orders_per_store_night"] = (
        city_night["night_orders"] / city_night["store_nights"]
    )
    city_night = city_night.sort_values("cm_per_order").reset_index(drop=True)

    # 3. City overall since launch (Night + Day)
    city_all = (
        sl.groupby("city", as_index=False)
        .agg(
            orders=("order_id", "count"),
            gross_gmv=("gmv", "sum"),
            refund_gmv=("refund_gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            variable_contribution=("variable_contribution", "sum"),
        )
        .merge(city_cal[["city", "total_store_cost"]], on="city", how="left")
    )
    city_all["net_contribution"] = (
        city_all["variable_contribution"] - city_all["total_store_cost"]
    )
    city_all["cm_per_order"] = city_all["net_contribution"] / city_all["orders"]
    city_all = city_all.sort_values("net_gmv", ascending=False).reset_index(drop=True)

    # 4. Hour-band profitability since launch (plus explicit zero-order store-night reconciliation row)
    hb = (
        sl.groupby("hour_band", as_index=False)
        .agg(
            orders=("order_id", "count"),
            gross_gmv=("gmv", "sum"),
            refund_gmv=("refund_gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            variable_contribution=("variable_contribution", "sum"),
            allocated_store_cost=("allocated_store_cost", "sum"),
        )
    )
    hb["hour_band"] = pd.Categorical(hb["hour_band"], categories=HOUR_BAND_ORDER, ordered=True)
    hb = hb.sort_values("hour_band").reset_index(drop=True)
    hb["hour_band"] = hb["hour_band"].astype(str)
    hb["var_cm_per_order"] = hb["variable_contribution"] / hb["orders"]
    hb["net_contribution"] = hb["variable_contribution"] - hb["allocated_store_cost"]
    hb["cm_per_order"] = hb["net_contribution"] / hb["orders"]

    if zero_order_fixed_cost > 0:
        unalloc_row = pd.DataFrame(
            [
                {
                    "hour_band": "Unallocated (Zero-order store-nights)",
                    "orders": 0,
                    "gross_gmv": 0.0,
                    "refund_gmv": 0.0,
                    "net_gmv": 0.0,
                    "net_revenue": 0.0,
                    "rider_cost": 0.0,
                    "packaging_cost": 0.0,
                    "variable_contribution": 0.0,
                    "allocated_store_cost": zero_order_fixed_cost,
                    "var_cm_per_order": np.nan,
                    "net_contribution": -zero_order_fixed_cost,
                    "cm_per_order": np.nan,
                }
            ]
        )
        hb = pd.concat([hb, unalloc_row], ignore_index=True)

    # 5. Store-level night summary (across all 57 nights per store)
    store_summary = (
        calendar.groupby(["store_id", "city"], as_index=False)
        .agg(
            store_nights=("order_date_ist", "count"),
            active_store_nights=("is_zero_order_night", lambda s: int((~s).sum())),
            zero_order_nights=("is_zero_order_night", "sum"),
            night_orders=("night_orders", "sum"),
            gross_gmv=("gross_gmv", "sum"),
            refund_gmv=("refund_gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            variable_contribution=("variable_contribution", "sum"),
            total_store_cost=("store_night_cost", "sum"),
            net_contribution=("net_contribution", "sum"),
        )
    )
    store_summary["var_cm_per_order"] = (
        store_summary["variable_contribution"] / store_summary["night_orders"]
    )
    store_summary["cm_per_order"] = (
        store_summary["net_contribution"] / store_summary["night_orders"]
    )
    store_summary["actual_orders_per_night"] = (
        store_summary["night_orders"] / store_summary["store_nights"]
    )
    store_summary["breakeven_orders_per_night"] = (
        2300.0 / store_summary["var_cm_per_order"]
    )
    store_summary["breakeven_feasible"] = store_summary["var_cm_per_order"] > 0

    return {
        "night_vs_day": night_vs_day,
        "city_night_profitability": city_night,
        "city_overall_since_launch": city_all,
        "hour_band_profitability": hb,
        "store_night_summary": store_summary,
    }


def build_user_experiment_metrics(
    orders_alloc: pd.DataFrame,
    experiment_assignment: pd.DataFrame,
    customers: pd.DataFrame,
) -> pd.DataFrame:
    """Build user-level experiment metrics table (one row per assigned user).

    Retains all 42,000 assigned users, filling zero-order users with 0s.
    All order metrics cover the since-launch period (`created_at_ist >= 2026-09-28`).
    """
    base = experiment_assignment.merge(
        customers[["customer_id", "city"]], on="customer_id", how="left", validate="one_to_one"
    )
    if base["city"].isna().any():
        raise ValueError("Some assigned customers are missing from customers.csv.")

    sl = orders_alloc.loc[orders_alloc["is_since_launch"]].copy()
    sl["night_order_flag"] = sl["is_night"].astype("int64")
    sl["day_order_flag"] = (~sl["is_night"]).astype("int64")

    user_agg = (
        sl.groupby("customer_id", as_index=False)
        .agg(
            night_orders_since_launch=("night_order_flag", "sum"),
            day_orders_since_launch=("day_order_flag", "sum"),
            gross_gmv=("gmv", "sum"),
            discounts=("discount", "sum"),
            delivery_fees=("delivery_fee", "sum"),
            refunded_gmv=("refund_gmv", "sum"),
            variable_contribution=("variable_contribution", "sum"),
            allocated_store_cost=("allocated_store_cost", "sum"),
        )
    )

    out = base.merge(user_agg, on="customer_id", how="left", validate="one_to_one")
    int_cols = ["night_orders_since_launch", "day_orders_since_launch"]
    float_cols = [
        "gross_gmv",
        "discounts",
        "delivery_fees",
        "refunded_gmv",
        "variable_contribution",
        "allocated_store_cost",
    ]
    for col in int_cols:
        out[col] = out[col].fillna(0).astype("int64")
    for col in float_cols:
        out[col] = out[col].fillna(0.0).astype("float64")

    return out[
        [
            "customer_id",
            "experiment_group",
            "city",
            "assigned_at",
            "night_orders_since_launch",
            "day_orders_since_launch",
            "gross_gmv",
            "discounts",
            "delivery_fees",
            "refunded_gmv",
            "variable_contribution",
            "allocated_store_cost",
        ]
    ]


def run_financial_engine(
    cleaned_dir: str | Path = "data/cleaned",
    raw_dir: str | Path = ".",
    output_dir: Optional[str | Path] = "data/cleaned",
) -> FinancialModelOutput:
    """Execute the full Phase 2 financial calculation and experiment prep pipeline."""
    inputs = load_phase2_inputs(cleaned_dir=cleaned_dir, raw_dir=raw_dir)
    order_fin = build_order_financials(
        orders_delivered=inputs.orders_delivered,
        refund_transactions=inputs.refund_transactions,
        cost_rider_by_hour=inputs.cost_rider_by_hour,
        cost_sheet=inputs.cost_sheet,
    )
    calendar, orders_alloc = build_store_night_calendar(
        order_financials=order_fin,
        stores=inputs.stores,
        cost_sheet=inputs.cost_sheet,
    )
    summaries = summarize_profitability(orders_alloc=orders_alloc, calendar=calendar)
    user_exp = build_user_experiment_metrics(
        orders_alloc=orders_alloc,
        experiment_assignment=inputs.experiment_assignment,
        customers=inputs.customers,
    )

    if output_dir is not None:
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        calendar.to_csv(out_path / "store_night_costs.csv", index=False)
        user_exp.to_csv(out_path / "user_experiment_metrics.csv", index=False)
        summaries["night_vs_day"].to_csv(out_path / "profitability_night_vs_day.csv", index=False)
        summaries["city_night_profitability"].to_csv(out_path / "profitability_city_night.csv", index=False)
        summaries["hour_band_profitability"].to_csv(out_path / "profitability_hour_band.csv", index=False)
        summaries["store_night_summary"].to_csv(out_path / "profitability_store_night.csv", index=False)

    return FinancialModelOutput(
        order_financials=orders_alloc,
        store_night_calendar=calendar,
        night_vs_day=summaries["night_vs_day"],
        city_night_profitability=summaries["city_night_profitability"],
        city_overall_since_launch=summaries["city_overall_since_launch"],
        hour_band_profitability=summaries["hour_band_profitability"],
        store_night_summary=summaries["store_night_summary"],
        user_experiment_metrics=user_exp,
    )


if __name__ == "__main__":
    model = run_financial_engine()
    print("=== Night vs Day Since Launch ===")
    print(model.night_vs_day.to_string(index=False))
    print("\n=== City Night Profitability ===")
    print(model.city_night_profitability.to_string(index=False))
    print("\n=== Hour Band Profitability ===")
    print(model.hour_band_profitability.to_string(index=False))
    print(f"\nStore-night records: {len(model.store_night_calendar):,}")
    print(f"User experiment rows: {len(model.user_experiment_metrics):,}")
