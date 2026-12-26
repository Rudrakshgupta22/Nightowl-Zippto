"""Zippto Night Owl — Interactive Business Intelligence Dashboard (Phase 4).

Run locally:
    streamlit run app.py
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Tuple

import duckdb
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from scipy import stats
import streamlit as st

from src.finance import (
    HOUR_BAND_ORDER,
    build_order_financials,
    build_store_night_calendar,
    compute_breakeven_orders,
)

BASE_DIR = Path(__file__).resolve().parent
CLEANED_DIR = BASE_DIR / "data" / "cleaned"

LAUNCH_DATE = pd.Timestamp("2026-09-28")
DATASET_START = pd.Timestamp("2026-08-03")

PALETTE = {
    "navy": "#0B1120",
    "surface": "#111A2E",
    "border": "#1E293B",
    "blue": "#4F8BF9",
    "blue_light": "#60A5FA",
    "teal": "#2DD4BF",
    "green": "#34D399",
    "amber": "#FBBF24",
    "red": "#F87171",
    "muted": "#94A3B8",
    "text": "#E6EDF7",
}


def _week_label_from_date(dt_series: pd.Series) -> pd.Series:
    """Map IST date strings or Timestamps to consistent calendar week labels."""
    dts = pd.to_datetime(dt_series)
    days_from_start = (dts - DATASET_START).dt.days
    week_idx = (days_from_start // 7) + 1
    labels = []
    for d, w in zip(dts, week_idx):
        if d.strftime("%Y-%m-%d") == "2026-11-23":
            labels.append("Nov 23 (Partial)")
        else:
            wk_start = (DATASET_START + pd.Timedelta(days=int(w - 1) * 7)).strftime("%b %d")
            wk_end = (DATASET_START + pd.Timedelta(days=int(w) * 7 - 1)).strftime("%b %d")
            tag = " · Launch" if w >= 9 else " · Pre"
            labels.append(f"W{int(w):02d} ({wk_start}–{wk_end}{tag})")
    return pd.Series(labels, index=dt_series.index, dtype="string")


def _all_week_options() -> List[str]:
    """Return ordered list of all 16 full weeks plus Nov 23 (Partial)."""
    opts: List[str] = []
    for w in range(1, 17):
        wk_start = (DATASET_START + pd.Timedelta(days=(w - 1) * 7)).strftime("%b %d")
        wk_end = (DATASET_START + pd.Timedelta(days=w * 7 - 1)).strftime("%b %d")
        tag = " · Launch" if w >= 9 else " · Pre"
        opts.append(f"W{w:02d} ({wk_start}–{wk_end}{tag})")
    opts.append("Nov 23 (Partial)")
    return opts


WEEK_OPTIONS = _all_week_options()
PRE_LAUNCH_WEEKS = WEEK_OPTIONS[:8]
SINCE_LAUNCH_WEEKS = WEEK_OPTIONS[8:]


def _inject_theme_css() -> None:
    """Apply clean dark analytics styling with restrained blue accents."""
    st.markdown(
        f"""
        <style>
        .stApp {{
            background-color: {PALETTE['navy']};
            color: {PALETTE['text']};
        }}
        section[data-testid="stSidebar"] {{
            background-color: #0E1628;
            border-right: 1px solid {PALETTE['border']};
        }}
        .kpi-card {{
            background-color: {PALETTE['surface']};
            border: 1px solid {PALETTE['border']};
            border-radius: 10px;
            padding: 14px 16px;
            margin-bottom: 10px;
        }}
        .kpi-label {{
            font-size: 0.78rem;
            font-weight: 600;
            color: {PALETTE['muted']};
            text-transform: uppercase;
            letter-spacing: 0.04em;
            margin-bottom: 4px;
        }}
        .kpi-value {{
            font-size: 1.52rem;
            font-weight: 700;
            color: {PALETTE['text']};
            line-height: 1.2;
        }}
        .kpi-sub {{
            font-size: 0.78rem;
            color: {PALETTE['muted']};
            margin-top: 4px;
        }}
        .callout-box {{
            background-color: {PALETTE['surface']};
            border-left: 3px solid {PALETTE['blue']};
            border-radius: 6px;
            padding: 12px 16px;
            margin: 10px 0 16px 0;
            font-size: 0.92rem;
            line-height: 1.5;
        }}
        .callout-warn {{
            border-left-color: {PALETTE['amber']};
        }}
        .callout-neg {{
            border-left-color: {PALETTE['red']};
        }}
        .badge-sig {{
            display: inline-block;
            padding: 2px 8px;
            border-radius: 4px;
            background-color: rgba(52, 211, 153, 0.16);
            color: {PALETTE['green']};
            font-size: 0.75rem;
            font-weight: 600;
        }}
        .badge-ns {{
            display: inline-block;
            padding: 2px 8px;
            border-radius: 4px;
            background-color: rgba(148, 163, 184, 0.16);
            color: {PALETTE['muted']};
            font-size: 0.75rem;
            font-weight: 600;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _plotly_layout(fig: go.Figure, height: int = 380, title: str = "") -> go.Figure:
    """Apply consistent dark analytics styling to a Plotly figure."""
    fig.update_layout(
        template="plotly_dark",
        height=height,
        title=dict(text=title, font=dict(size=15, color=PALETTE["text"]), x=0.01),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=PALETTE["text"], size=12),
        margin=dict(l=40, r=20, t=48, b=40),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0),
    )
    fig.update_xaxes(gridcolor=PALETTE["border"], zerolinecolor=PALETTE["border"])
    fig.update_yaxes(gridcolor=PALETTE["border"], zerolinecolor=PALETTE["border"])
    return fig


def _render_kpi_card(col, label: str, value: str, sub: str = "", help_text: str = "") -> None:
    """Render a clean KPI card with optional tooltip caption."""
    with col:
        tooltip_html = f" title='{help_text}'" if help_text else ""
        info_badge = " ⓘ" if help_text else ""
        st.markdown(
            f"""
            <div class="kpi-card"{tooltip_html}>
                <div class="kpi-label">{label}{info_badge}</div>
                <div class="kpi-value">{value}</div>
                <div class="kpi-sub">{sub}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _check_required_files() -> List[Path]:
    """Verify all required cleaned and configuration files exist."""
    required = [
        CLEANED_DIR / "orders_delivered.csv",
        CLEANED_DIR / "refund_transactions.csv",
        CLEANED_DIR / "cleaning_audit.csv",
        CLEANED_DIR / "user_experiment_metrics.csv",
        CLEANED_DIR / "question_answers.csv",
        CLEANED_DIR / "experiment_randomisation_checks.csv",
        CLEANED_DIR / "experiment_summary.csv",
        CLEANED_DIR / "experiment_weekly_novelty.csv",
        BASE_DIR / "stores.csv",
        BASE_DIR / "customers.csv",
        BASE_DIR / "experiment_assignment.csv",
        BASE_DIR / "cost_rider_by_hour.csv",
        BASE_DIR / "cost_sheet.json",
    ]
    return [p for p in required if not p.exists()]


@st.cache_data(show_spinner="Loading cleaned datasets and financial model...")
def load_dashboard_data() -> Dict[str, object]:
    """Load all cleaned tables, enrich order financials, and attach experiment arms."""
    orders_delivered = pd.read_csv(
        CLEANED_DIR / "orders_delivered.csv",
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
    refunds = pd.read_csv(
        CLEANED_DIR / "refund_transactions.csv",
        dtype={"order_id": "string", "parent_order_id": "string", "parent_city": "string"},
    )
    stores = pd.read_csv(
        BASE_DIR / "stores.csv",
        dtype={"store_id": "string", "city": "string", "night_enabled": "bool"},
    )
    customers = pd.read_csv(
        BASE_DIR / "customers.csv",
        dtype={"customer_id": "string", "city": "string", "signup_date": "string"},
    )
    exp_assign = pd.read_csv(
        BASE_DIR / "experiment_assignment.csv",
        dtype={"customer_id": "string", "experiment_group": "string", "assigned_at": "string"},
    )
    rider_cost = pd.read_csv(
        BASE_DIR / "cost_rider_by_hour.csv",
        dtype={"hour": "int64", "rider_cost_per_order": "float64"},
    )
    with (BASE_DIR / "cost_sheet.json").open("r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    order_fin = build_order_financials(orders_delivered, refunds, rider_cost, cost_sheet)
    calendar, orders_alloc = build_store_night_calendar(order_fin, stores, cost_sheet)

    orders_alloc = orders_alloc.merge(
        exp_assign[["customer_id", "experiment_group"]],
        on="customer_id",
        how="left",
        validate="many_to_one",
    )
    orders_alloc["week_label"] = _week_label_from_date(orders_alloc["order_date_ist"])
    orders_alloc["week_num"] = (
        (pd.to_datetime(orders_alloc["order_date_ist"]) - DATASET_START).dt.days // 7
    ) + 1
    calendar["week_label"] = _week_label_from_date(calendar["order_date_ist"])

    user_exp = pd.read_csv(
        CLEANED_DIR / "user_experiment_metrics.csv",
        dtype={"customer_id": "string", "experiment_group": "string", "city": "string"},
    )

    return {
        "orders": orders_alloc,
        "refunds": refunds,
        "store_nights": calendar,
        "stores": stores,
        "customers": customers,
        "exp_assign": exp_assign,
        "user_exp": user_exp,
        "cost_sheet": cost_sheet,
        "cleaning_audit": pd.read_csv(CLEANED_DIR / "cleaning_audit.csv"),
        "question_answers": pd.read_csv(CLEANED_DIR / "question_answers.csv"),
        "exp_randomisation": pd.read_csv(CLEANED_DIR / "experiment_randomisation_checks.csv"),
        "exp_summary": pd.read_csv(CLEANED_DIR / "experiment_summary.csv"),
        "exp_weekly": pd.read_csv(CLEANED_DIR / "experiment_weekly_novelty.csv"),
    }


def apply_filters(
    orders: pd.DataFrame,
    store_nights: pd.DataFrame,
    user_exp: pd.DataFrame,
    cities: List[str],
    hour_bands: List[str],
    weeks: List[str],
    exp_groups: List[str],
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Filter orders, store-night calendar (retaining zero-order nights), and assigned users."""
    ord_mask = (
        orders["city"].isin(cities)
        & orders["hour_band"].isin(hour_bands)
        & orders["week_label"].isin(weeks)
        & orders["experiment_group"].isin(exp_groups)
    )
    f_orders = orders.loc[ord_mask]

    # Store-night fixed costs apply when any night hour band is included
    has_night_band = any(b in hour_bands for b in ["00:00-01:59", "02:00-03:59"])
    if has_night_band:
        sn_mask = store_nights["city"].isin(cities) & store_nights["week_label"].isin(weeks)
        f_sn = store_nights.loc[sn_mask]
    else:
        f_sn = store_nights.iloc[0:0]

    # User-level table preserves all zero-order assigned users in selected cities/arms
    u_mask = user_exp["city"].isin(cities) & user_exp["experiment_group"].isin(exp_groups)
    f_users = user_exp.loc[u_mask]
    return f_orders, f_sn, f_users


def _fixed_cost_applicable(
    hour_bands: List[str], exp_groups: List[str]
) -> Tuple[bool, str]:
    """Explain when store-night fixed cost applies cleanly vs requires care."""
    has_night = any(b in hour_bands for b in ["00:00-01:59", "02:00-03:59"])
    if not has_night:
        return False, "No night hour bands (00:00–03:59 IST) selected; store-night fixed cost is ₹0."
    if len(exp_groups) < 2:
        return (
            False,
            "Single experiment arm selected: store-night fixed cost (₹2,300/store-night) is a shared store capacity cost and is not causally attributable to a single arm.",
        )
    return True, "All night store-nights (including zero-order nights) in selected cities & weeks are included."


def render_executive_overview(
    f_orders: pd.DataFrame,
    f_sn: pd.DataFrame,
    hour_bands: List[str],
    exp_groups: List[str],
) -> None:
    st.header("Executive Overview")
    st.caption(
        "Core business KPIs across selected filters. Night Owl launched in Week 9 (2026-09-28 IST); "
        "night vs. day unit economics below reflect since-launch delivered orders within the active filter selection."
    )

    if f_orders.empty:
        st.warning("No delivered orders match the current filter selection.")
        return

    sl = f_orders.loc[f_orders["is_since_launch"]]
    sl_night = sl.loc[sl["is_night"]]
    sl_day = sl.loc[~sl["is_night"]]

    total_orders = len(f_orders)
    total_gross_gmv = float(f_orders["gmv"].sum())
    total_net_gmv = float(f_orders["net_gmv"].sum())
    overall_aov = total_gross_gmv / total_orders if total_orders else 0.0
    overall_ontime = float(f_orders["is_on_time"].mean() * 100.0) if total_orders else 0.0

    night_share = (len(sl_night) / len(sl) * 100.0) if len(sl) else 0.0
    fixed_ok, fixed_note = _fixed_cost_applicable(hour_bands, exp_groups)
    fixed_cost_val = float(f_sn["store_night_cost"].sum()) if fixed_ok else 0.0

    night_cm_per_order = (
        (float(sl_night["variable_contribution"].sum()) - fixed_cost_val) / len(sl_night)
        if len(sl_night)
        else 0.0
    )
    day_cm_per_order = (
        float(sl_day["variable_contribution"].sum()) / len(sl_day) if len(sl_day) else 0.0
    )
    if len(sl_night):
        night_cust_cnt = sl_night.groupby("customer_id").size()
        night_repeat_rate = float((night_cust_cnt >= 2).mean() * 100.0)
    else:
        night_repeat_rate = 0.0

    r1 = st.columns(4)
    _render_kpi_card(
        r1[0],
        "Delivered Orders",
        f"{total_orders:,}",
        f"Since launch: {len(sl):,}",
        "Deduplicated, non-test DELIVERED orders matching active filters.",
    )
    _render_kpi_card(
        r1[1],
        "Total GMV (Gross / Net)",
        f"₹{total_gross_gmv / 1e6:,.2f}M",
        f"Net GMV: ₹{total_net_gmv / 1e6:,.2f}M",
        "Gross GMV minus linked -R refund GMV equals Net GMV.",
    )
    _render_kpi_card(
        r1[2],
        "Average Order Value",
        f"₹{overall_aov:,.2f}",
        f"Night: ₹{sl_night['gmv'].mean():,.2f}" if len(sl_night) else "No night orders",
        "Gross delivered GMV divided by delivered order count.",
    )
    _render_kpi_card(
        r1[3],
        "Night Order Share (Since Launch)",
        f"{night_share:.2f}%",
        f"{len(sl_night):,} night / {len(sl):,} orders",
        "Share of since-launch delivered orders placed 00:00–03:59 IST.",
    )

    r2 = st.columns(4)
    _render_kpi_card(
        r2[0],
        "Night CM / Order (Since Launch)",
        f"-₹{abs(night_cm_per_order):,.2f}" if night_cm_per_order < 0 else f"₹{night_cm_per_order:,.2f}",
        "Includes ₹2,300/store-night" if fixed_ok else "Variable CM only",
        "22%*(GMV - discount + refund_gmv) + delivery_fee - rider - packaging - store_night_cost.",
    )
    _render_kpi_card(
        r2[1],
        "Day CM / Order (Since Launch)",
        f"₹{day_cm_per_order:,.2f}",
        f"Based on {len(sl_day):,} day orders",
        "Contribution margin per delivered order (04:00–23:59 IST).",
    )
    _render_kpi_card(
        r2[2],
        "Night Repeat Rate",
        f"{night_repeat_rate:.2f}%",
        f"Among {sl_night['customer_id'].nunique():,} night customers" if len(sl_night) else "N/A",
        "Customers with 2+ delivered night orders / customers with 1+ delivered night order since launch.",
    )
    _render_kpi_card(
        r2[3],
        "On-Time Delivery %",
        f"{overall_ontime:.2f}%",
        f"Night: {sl_night['is_on_time'].mean()*100:.2f}% | Day: {sl_day['is_on_time'].mean()*100:.2f}%"
        if (len(sl_night) and len(sl_day))
        else "Filtered selection",
        "Share of delivered orders with delivered_minutes <= promised_minutes.",
    )

    if not fixed_ok:
        st.markdown(f"<div class='callout-box callout-warn'><b>Fixed Store Cost Note:</b> {fixed_note}</div>", unsafe_allow_html=True)

    # Weekly Night vs Day Trend
    wk_trend = (
        f_orders.groupby(["week_num", "week_label", "is_night"], as_index=False)
        .agg(orders=("order_id", "count"), gmv=("gmv", "sum"))
        .sort_values("week_num")
    )
    wk_trend["Segment"] = np.where(wk_trend["is_night"], "Night (00:00–03:59 IST)", "Day (04:00–23:59 IST)")

    c1, c2 = st.columns(2)
    with c1:
        fig_wk = px.bar(
            wk_trend,
            x="week_num",
            y="orders",
            color="Segment",
            color_discrete_map={"Night (00:00–03:59 IST)": PALETTE["blue"], "Day (04:00–23:59 IST)": "#334155"},
            barmode="stack",
            labels={"week_num": "Dataset Week (Launch = W09)", "orders": "Delivered Orders"},
        )
        fig_wk.add_vline(x=8.5, line_dash="dash", line_color=PALETTE["amber"], annotation_text="Night Owl Launch (W09)")
        _plotly_layout(fig_wk, height=370, title="Weekly Delivered Orders: Night vs. Day")
        st.plotly_chart(fig_wk, width="stretch")

    with c2:
        daily = (
            f_orders.groupby(["order_date_ist", "is_night"], as_index=False)
            .agg(net_gmv=("net_gmv", "sum"))
            .sort_values("order_date_ist")
        )
        daily["Segment"] = np.where(daily["is_night"], "Night", "Day")
        fig_daily = px.line(
            daily,
            x="order_date_ist",
            y="net_gmv",
            color="Segment",
            color_discrete_map={"Night": PALETTE["blue"], "Day": PALETTE["teal"]},
            labels={"order_date_ist": "Date (IST)", "net_gmv": "Net GMV (₹)"},
        )
        _plotly_layout(fig_daily, height=370, title="Daily Net GMV Trend (Night vs. Day)")
        st.plotly_chart(fig_daily, width="stretch")

    st.markdown(
        """
        <div class="callout-box">
        <b>Executive Interpretation:</b> Night Owl achieved strong product-market stickiness (<b>85.72%</b> repeat rate,
        <b>80.31%</b> on-time SLA vs. 66.58% during the day, and <b>16.89%</b> post-launch order share), but runs at
        <b>-₹25.62</b> net contribution per night order (<b>-₹751,693</b> overall) because average store volume
        (32.2 orders/night) sits well below the <b>50.1 orders/night</b> break-even needed to cover the ₹2,300 store-night
        operating cost. Meanwhile, the free-delivery test lifted order frequency (+14.85%) without adding new users or
        basket size, cutting night variable margin by 33.13% before its lift faded to zero by Week 8.
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_unit_economics(
    f_orders: pd.DataFrame,
    f_sn: pd.DataFrame,
    hour_bands: List[str],
    exp_groups: List[str],
) -> None:
    st.header("Unit Economics & Break-Even Analysis")
    st.caption(
        "Full contribution waterfall: 22% × (GMV − Discount + Refund GMV) + Delivery Fee − Rider Cost − Packaging − Store-Night Fixed Cost."
    )

    sl = f_orders.loc[f_orders["is_since_launch"]]
    if sl.empty:
        st.warning("Select at least one post-launch week (W09–W16) to inspect since-launch unit economics.")
        return

    seg_choice = st.radio(
        "Segment Scope for Waterfall",
        ["Night Only (00:00–03:59 IST)", "Day Only (04:00–23:59 IST)", "All Since-Launch Orders"],
        horizontal=True,
    )
    if seg_choice.startswith("Night"):
        sub = sl.loc[sl["is_night"]]
        include_store_cost = True
    elif seg_choice.startswith("Day"):
        sub = sl.loc[~sl["is_night"]]
        include_store_cost = False
    else:
        sub = sl
        include_store_cost = True

    if sub.empty:
        st.warning("No orders in this segment under current filters.")
        return

    fixed_ok, fixed_note = _fixed_cost_applicable(hour_bands, exp_groups)
    gross_goods_gm = float((0.22 * sub["gmv"]).sum())
    discount_drag = float((-0.22 * sub["discount"]).sum())
    refund_rev = float((0.22 * sub["refund_gmv"]).sum())
    delivery_fees = float(sub["delivery_fee"].sum())
    rider_cost = float(-sub["rider_cost"].sum())
    packaging_cost = float(-sub["packaging_cost"].sum())
    var_cm = float(sub["variable_contribution"].sum())

    active_store_cost = float(-f_sn["allocated_store_cost_total"].sum()) if (include_store_cost and fixed_ok) else 0.0
    zero_order_store_cost = float(-f_sn["unallocated_zero_order_cost"].sum()) if (include_store_cost and fixed_ok) else 0.0
    net_cm = var_cm + active_store_cost + zero_order_store_cost

    # Waterfall chart
    measures = ["relative", "relative", "relative", "relative", "relative", "relative", "total"]
    labels = [
        "Gross Goods Margin (22%)",
        "Discount Impact (-22%)",
        "Refund Reversal (-22%)",
        "Delivery Fees",
        "Rider Cost",
        "Packaging (₹7/ord)",
        "Variable Contribution",
    ]
    values = [gross_goods_gm, discount_drag, refund_rev, delivery_fees, rider_cost, packaging_cost, 0.0]

    if include_store_cost and fixed_ok:
        measures.extend(["relative", "relative", "total"])
        labels.extend(["Active Store-Night Cost", "Zero-Order Store-Nights", "Net Contribution"])
        values.extend([active_store_cost, zero_order_store_cost, 0.0])

    fig_wf = go.Figure(
        go.Waterfall(
            orientation="v",
            measure=measures,
            x=labels,
            y=values,
            text=[f"₹{v / 1e5:+,.2f}L" if m != "total" else "" for v, m in zip(values, measures)],
            textposition="outside",
            increasing={"marker": {"color": PALETTE["green"]}},
            decreasing={"marker": {"color": PALETTE["red"]}},
            totals={"marker": {"color": PALETTE["blue"]}},
            connector={"line": {"color": PALETTE["muted"], "width": 1}},
        )
    )
    _plotly_layout(fig_wf, height=430, title=f"Profitability Waterfall — {seg_choice} ({len(sub):,} Orders)")
    st.plotly_chart(fig_wf, width="stretch")

    # Zero-order store-night explicit reconciliation box
    c1, c2, c3, c4 = st.columns(4)
    _render_kpi_card(c1, "Variable Contribution", f"₹{var_cm:,.0f}", f"₹{var_cm / len(sub):,.2f} / order")
    _render_kpi_card(
        c2,
        "Active Store-Night Cost",
        f"₹{abs(active_store_cost):,.0f}",
        f"{int((~f_sn['is_zero_order_night']).sum()):,} active store-nights" if fixed_ok else "N/A",
    )
    _render_kpi_card(
        c3,
        "Zero-Order Store-Night Cost",
        f"₹{abs(zero_order_store_cost):,.0f}",
        f"{int(f_sn['is_zero_order_night'].sum()):,} zero-order nights (retained)" if fixed_ok else "N/A",
        "2026-11-23 had 0 delivered orders across all 16 night stores; ₹36,800 fixed cost is explicitly retained.",
    )
    _render_kpi_card(
        c4,
        "Net Contribution",
        f"₹{net_cm:,.0f}",
        f"₹{net_cm / len(sub):,.2f} / order",
    )

    if not fixed_ok and include_store_cost:
        st.info(fixed_note)

    # Break-even analysis at City and Store levels (using filtered night orders + store-night calendar)
    st.subheader("Night Break-Even Analysis (City & Store Level)")
    if f_sn.empty:
        st.info("No store-night records match the active City / Week / Hour-band filter.")
        return

    night_sub = sl.loc[sl["is_night"]]
    store_agg = (
        night_sub.groupby(["store_id", "city"], as_index=False)
        .agg(night_orders=("order_id", "count"), var_cm=("variable_contribution", "sum"))
    )
    cal_store = (
        f_sn.groupby(["store_id", "city"], as_index=False)
        .agg(
            store_nights=("store_night_cost", "count"),
            zero_order_nights=("is_zero_order_night", "sum"),
            fixed_cost=("store_night_cost", "sum"),
        )
    )
    store_be = cal_store.merge(store_agg, on=["store_id", "city"], how="left").fillna(
        {"night_orders": 0, "var_cm": 0.0}
    )
    store_be["var_cm_per_order"] = np.where(
        store_be["night_orders"] > 0, store_be["var_cm"] / store_be["night_orders"], 0.0
    )
    store_be["actual_orders_per_night"] = store_be["night_orders"] / store_be["store_nights"]
    be_vals = [compute_breakeven_orders(2300.0, v) for v in store_be["var_cm_per_order"]]
    store_be["breakeven_orders_per_night"] = [b[0] for b in be_vals]
    store_be["breakeven_feasible"] = [b[1] for b in be_vals]
    store_be["net_cm"] = store_be["var_cm"] - store_be["fixed_cost"]
    store_be["cm_per_order"] = np.where(
        store_be["night_orders"] > 0, store_be["net_cm"] / store_be["night_orders"], np.nan
    )
    store_be["gap_orders_per_night"] = (
        store_be["breakeven_orders_per_night"] - store_be["actual_orders_per_night"]
    )

    fig_be = go.Figure()
    sb_sorted = store_be.sort_values("actual_orders_per_night")
    fig_be.add_trace(
        go.Bar(
            x=sb_sorted["store_id"],
            y=sb_sorted["actual_orders_per_night"],
            name="Actual Orders / Store-Night",
            marker_color=PALETTE["blue"],
        )
    )
    fig_be.add_trace(
        go.Scatter(
            x=sb_sorted["store_id"],
            y=sb_sorted["breakeven_orders_per_night"],
            mode="markers+lines",
            name="Break-Even Required / Store-Night",
            line=dict(color=PALETTE["amber"], dash="dash"),
            marker=dict(size=8),
        )
    )
    _plotly_layout(fig_be, height=370, title="Store Break-Even Requirement vs. Actual Night Orders / Store-Night")
    st.plotly_chart(fig_be, width="stretch")

    st.dataframe(
        store_be.sort_values("cm_per_order")[
            [
                "store_id",
                "city",
                "store_nights",
                "zero_order_nights",
                "night_orders",
                "var_cm_per_order",
                "cm_per_order",
                "actual_orders_per_night",
                "breakeven_orders_per_night",
                "gap_orders_per_night",
                "breakeven_feasible",
            ]
        ].round(2),
        width="stretch",
        hide_index=True,
    )


def render_city_intelligence(
    f_orders: pd.DataFrame,
    f_sn: pd.DataFrame,
    stores_dim: pd.DataFrame,
    hour_bands: List[str],
    exp_groups: List[str],
) -> None:
    st.header("City Intelligence & Store/Order Drill-Down")
    st.caption("City performance comparison across Bengaluru, Mumbai, Gurugram, and Hyderabad, plus interactive City → Store → Orders drill-down powered by DuckDB.")

    if f_orders.empty:
        st.warning("No orders match the active filters.")
        return

    fixed_ok, fixed_note = _fixed_cost_applicable(hour_bands, exp_groups)
    sl = f_orders.loc[f_orders["is_since_launch"]]

    # City comparison table
    city_all = (
        f_orders.groupby("city", as_index=False)
        .agg(
            orders=("order_id", "count"),
            gross_gmv=("gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            var_cm=("variable_contribution", "sum"),
        )
    )
    city_all["aov"] = city_all["gross_gmv"] / city_all["orders"]

    sl_night = sl.loc[sl["is_night"]]
    city_night = (
        sl_night.groupby("city", as_index=False)
        .agg(night_orders=("order_id", "count"), night_var_cm=("variable_contribution", "sum"))
    )
    if fixed_ok and not f_sn.empty:
        cal_city = f_sn.groupby("city", as_index=False).agg(
            store_nights=("store_night_cost", "count"),
            store_cost=("store_night_cost", "sum"),
        )
    else:
        cal_city = pd.DataFrame({"city": city_all["city"], "store_nights": 0, "store_cost": 0.0})

    city_tbl = (
        city_all.merge(city_night, on="city", how="left")
        .merge(cal_city, on="city", how="left")
        .fillna({"night_orders": 0, "night_var_cm": 0.0, "store_nights": 0, "store_cost": 0.0})
    )
    city_tbl["night_net_cm"] = city_tbl["night_var_cm"] - city_tbl["store_cost"]
    city_tbl["night_cm_per_order"] = np.where(
        city_tbl["night_orders"] > 0, city_tbl["night_net_cm"] / city_tbl["night_orders"], np.nan
    )
    city_tbl["overall_net_cm"] = city_tbl["var_cm"] - city_tbl["store_cost"]
    city_tbl["overall_cm_per_order"] = city_tbl["overall_net_cm"] / city_tbl["orders"]
    city_tbl["var_cm_per_night_order"] = np.where(
        city_tbl["night_orders"] > 0, city_tbl["night_var_cm"] / city_tbl["night_orders"], 0.0
    )
    city_tbl["breakeven_per_night"] = np.where(
        city_tbl["var_cm_per_night_order"] > 0, 2300.0 / city_tbl["var_cm_per_night_order"], np.nan
    )
    city_tbl["actual_per_night"] = np.where(
        city_tbl["store_nights"] > 0, city_tbl["night_orders"] / city_tbl["store_nights"], 0.0
    )
    city_tbl["breakeven_gap_orders"] = city_tbl["breakeven_per_night"] - city_tbl["actual_per_night"]

    c1, c2 = st.columns(2)
    with c1:
        fig_gmv = px.bar(
            city_tbl.sort_values("net_gmv", ascending=False),
            x="city",
            y="net_gmv",
            color="city",
            text_auto=".3s",
            labels={"city": "City", "net_gmv": "Net GMV (₹)"},
        )
        fig_gmv.update_layout(showlegend=False)
        _plotly_layout(fig_gmv, height=350, title="Net GMV by City (Filtered)")
        st.plotly_chart(fig_gmv, width="stretch")

    with c2:
        fig_cm = px.bar(
            city_tbl.sort_values("night_cm_per_order"),
            x="city",
            y="night_cm_per_order",
            color="night_cm_per_order",
            color_continuous_scale=["#F87171", "#FBBF24", "#34D399"],
            text_auto=".2f",
            labels={"city": "City", "night_cm_per_order": "Night CM / Order (₹)"},
        )
        fig_cm.add_hline(y=0, line_dash="dash", line_color=PALETTE["muted"])
        _plotly_layout(fig_cm, height=350, title="Night Contribution Margin / Order by City (Since Launch)")
        st.plotly_chart(fig_cm, width="stretch")

    st.dataframe(
        city_tbl[
            [
                "city",
                "orders",
                "net_gmv",
                "aov",
                "night_orders",
                "night_cm_per_order",
                "overall_net_cm",
                "overall_cm_per_order",
                "actual_per_night",
                "breakeven_per_night",
                "breakeven_gap_orders",
            ]
        ].round(2),
        width="stretch",
        hide_index=True,
    )

    if not fixed_ok:
        st.info(fixed_note)

    # Interactive Drill-Down: City -> Store -> Orders using DuckDB
    st.subheader("Interactive Drill-Down: City → Store → Orders")
    con = duckdb.connect(database=":memory:")
    con.register("f_orders_tbl", f_orders)
    con.register("stores_tbl", stores_dim)
    con.register("f_sn_tbl", f_sn)

    avail_cities = sorted(city_tbl["city"].tolist())
    sel_city = st.selectbox("1. Select City", avail_cities, key="drill_city")

    store_sql = """
        WITH ord_agg AS (
            SELECT
                store_id,
                COUNT(*) AS orders,
                SUM(CASE WHEN is_since_launch AND is_night THEN 1 ELSE 0 END) AS night_orders,
                ROUND(SUM(net_gmv), 2) AS net_gmv,
                ROUND(AVG(gmv), 2) AS aov,
                ROUND(100.0 * AVG(CASE WHEN is_on_time THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct,
                ROUND(SUM(variable_contribution), 2) AS variable_cm
            FROM f_orders_tbl
            WHERE city = ?
            GROUP BY store_id
        ),
        sn_agg AS (
            SELECT store_id, SUM(store_night_cost) AS store_night_cost
            FROM f_sn_tbl
            WHERE city = ?
            GROUP BY store_id
        )
        SELECT
            s.store_id,
            s.city,
            s.night_enabled,
            COALESCE(o.orders, 0) AS orders,
            COALESCE(o.night_orders, 0) AS night_orders,
            COALESCE(o.net_gmv, 0.0) AS net_gmv,
            COALESCE(o.aov, 0.0) AS aov,
            COALESCE(o.on_time_pct, 0.0) AS on_time_pct,
            COALESCE(o.variable_cm, 0.0) AS variable_cm,
            COALESCE(sn.store_night_cost, 0.0) AS store_night_cost,
            ROUND(COALESCE(o.variable_cm, 0.0) - COALESCE(sn.store_night_cost, 0.0), 2) AS net_cm
        FROM stores_tbl s
        LEFT JOIN ord_agg o ON s.store_id = o.store_id
        LEFT JOIN sn_agg sn ON s.store_id = sn.store_id
        WHERE s.city = ?
        ORDER BY s.store_id
    """
    store_drill = con.execute(store_sql, [sel_city, sel_city, sel_city]).df()
    if not fixed_ok:
        store_drill["store_night_cost"] = 0.0
        store_drill["net_cm"] = store_drill["variable_cm"]

    st.dataframe(store_drill, width="stretch", hide_index=True)

    avail_stores = store_drill.loc[store_drill["orders"] > 0, "store_id"].tolist()
    if not avail_stores:
        st.info("No matching orders in stores for this city under current filters.")
        con.close()
        return

    c_left, c_right = st.columns([2, 1])
    with c_left:
        sel_store = st.selectbox("2. Select Store to Inspect Actual Orders", avail_stores, key="drill_store")
    with c_right:
        row_limit = st.selectbox("3. Orders to Display", [50, 100, 250, 500], index=1)

    orders_sql = """
        SELECT
            order_id,
            created_at_ist,
            order_hour_ist,
            hour_band,
            customer_id,
            rider_id,
            experiment_group,
            ROUND(gmv, 2) AS gmv,
            ROUND(discount, 2) AS discount,
            ROUND(delivery_fee, 2) AS delivery_fee,
            ROUND(refund_gmv, 2) AS refund_gmv,
            ROUND(net_revenue, 2) AS net_revenue,
            ROUND(rider_cost, 2) AS rider_cost,
            ROUND(variable_contribution, 2) AS variable_cm,
            promised_minutes,
            delivered_minutes,
            is_on_time
        FROM f_orders_tbl
        WHERE city = ? AND store_id = ?
        ORDER BY created_at_ist DESC
        LIMIT ?
    """
    order_rows = con.execute(orders_sql, [sel_city, sel_store, row_limit]).df()
    con.close()
    st.caption(f"Showing most recent {len(order_rows)} actual cleaned delivered orders for store `{sel_store}` ({sel_city}).")
    st.dataframe(order_rows, width="stretch", hide_index=True)


def render_time_analysis(
    f_orders: pd.DataFrame,
    f_sn: pd.DataFrame,
    hour_bands: List[str],
    exp_groups: List[str],
) -> None:
    st.header("Time & SLA Analysis")
    st.caption("Hourly demand profile (00:00–23:59 IST), hour-band profitability, weekly trajectories, and on-time SLA performance.")

    if f_orders.empty:
        st.warning("No orders match the active filters.")
        return

    c1, c2 = st.columns(2)
    with c1:
        hourly = (
            f_orders.groupby("order_hour_ist", as_index=False)
            .agg(
                orders=("order_id", "count"),
                on_time_pct=("is_on_time", lambda s: s.mean() * 100.0),
                var_cm=("variable_contribution", "sum"),
            )
            .sort_values("order_hour_ist")
        )
        hourly["Window"] = np.where(hourly["order_hour_ist"] <= 3, "Night (00–03 IST)", "Day (04–23 IST)")
        fig_hr = px.bar(
            hourly,
            x="order_hour_ist",
            y="orders",
            color="Window",
            color_discrete_map={"Night (00–03 IST)": PALETTE["blue"], "Day (04–23 IST)": "#334155"},
            labels={"order_hour_ist": "Hour of Day (IST)", "orders": "Delivered Orders"},
        )
        _plotly_layout(fig_hr, height=360, title="Hourly Order Distribution (IST)")
        st.plotly_chart(fig_hr, width="stretch")

    with c2:
        wk_sla = (
            f_orders.groupby(["week_num", "is_night"], as_index=False)
            .agg(on_time_pct=("is_on_time", lambda s: s.mean() * 100.0), orders=("order_id", "count"))
            .sort_values("week_num")
        )
        wk_sla["Segment"] = np.where(wk_sla["is_night"], "Night", "Day")
        fig_sla = px.line(
            wk_sla,
            x="week_num",
            y="on_time_pct",
            color="Segment",
            markers=True,
            color_discrete_map={"Night": PALETTE["blue"], "Day": PALETTE["amber"]},
            labels={"week_num": "Week (Launch = W09)", "on_time_pct": "On-Time Delivery %"},
        )
        _plotly_layout(fig_sla, height=360, title="Weekly On-Time Delivery % (Night vs. Day)")
        st.plotly_chart(fig_sla, width="stretch")

    # Hour-Band Profitability Table (since launch)
    st.subheader("Hour-Band Profitability (Since Launch)")
    sl = f_orders.loc[f_orders["is_since_launch"]]
    if sl.empty:
        st.info("No post-launch orders in current filter selection.")
        return

    fixed_ok, _ = _fixed_cost_applicable(hour_bands, exp_groups)
    hb = (
        sl.groupby("hour_band", as_index=False)
        .agg(
            orders=("order_id", "count"),
            net_gmv=("net_gmv", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            variable_cm=("variable_contribution", "sum"),
            allocated_store_cost=("allocated_store_cost", "sum"),
        )
    )
    hb["hour_band"] = pd.Categorical(hb["hour_band"], categories=HOUR_BAND_ORDER, ordered=True)
    hb = hb.sort_values("hour_band").reset_index(drop=True)
    hb["hour_band"] = hb["hour_band"].astype(str)
    if not fixed_ok:
        hb["allocated_store_cost"] = 0.0
    hb["net_cm"] = hb["variable_cm"] - hb["allocated_store_cost"]
    hb["cm_per_order"] = hb["net_cm"] / hb["orders"]

    if fixed_ok and not f_sn.empty:
        zero_cost = float(f_sn["unallocated_zero_order_cost"].sum())
        if zero_cost > 0:
            hb = pd.concat(
                [
                    hb,
                    pd.DataFrame(
                        [
                            {
                                "hour_band": "Unallocated (Zero-order store-nights)",
                                "orders": 0,
                                "net_gmv": 0.0,
                                "net_revenue": 0.0,
                                "rider_cost": 0.0,
                                "packaging_cost": 0.0,
                                "variable_cm": 0.0,
                                "allocated_store_cost": zero_cost,
                                "net_cm": -zero_cost,
                                "cm_per_order": np.nan,
                            }
                        ]
                    ),
                ],
                ignore_index=True,
            )

    fig_hb = px.bar(
        hb.loc[hb["orders"] > 0],
        x="hour_band",
        y="cm_per_order",
        color="cm_per_order",
        color_continuous_scale=["#F87171", "#FBBF24", "#34D399"],
        text_auto=".2f",
        labels={"hour_band": "Hour Band (IST)", "cm_per_order": "Net CM / Order (₹)"},
    )
    fig_hb.add_hline(y=0, line_dash="dash", line_color=PALETTE["muted"])
    _plotly_layout(fig_hb, height=340, title="Net Contribution Margin per Order by Hour Band")
    st.plotly_chart(fig_hb, width="stretch")
    st.dataframe(hb.round(2), width="stretch", hide_index=True)


def render_experiment_lab(
    f_orders: pd.DataFrame,
    f_users: pd.DataFrame,
    exp_assign: pd.DataFrame,
    customers: pd.DataFrame,
    exp_randomisation: pd.DataFrame,
    exp_summary: pd.DataFrame,
    exp_weekly: pd.DataFrame,
    cities: List[str],
    hour_bands: List[str],
    weeks: List[str],
    exp_groups: List[str],
) -> None:
    st.header("Experiment Lab — Free Delivery Readout (M4)")
    st.caption(
        "User-level intent-to-treat analysis across all assigned customers (retaining zero-order users in the denominator). "
        "Statistically significant effects (p < 0.05) are explicitly distinguished from inconclusive results."
    )

    is_default_exp_scope = (
        set(cities) == {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
        and set(hour_bands) == set(HOUR_BAND_ORDER)
        and set(weeks) == set(WEEK_OPTIONS)
        and set(exp_groups) == {"free_delivery", "control"}
    )

    # User-level denominator ALWAYS includes all assigned users in selected cities & experiment groups
    assigned_base = exp_assign.merge(customers[["customer_id", "city"]], on="customer_id", how="left")
    assigned_base = assigned_base.loc[
        assigned_base["city"].isin(cities) & assigned_base["experiment_group"].isin(exp_groups)
    ].copy()

    n_fd = int((assigned_base["experiment_group"] == "free_delivery").sum())
    n_ctrl = int((assigned_base["experiment_group"] == "control").sum())

    c1, c2, c3 = st.columns(3)
    _render_kpi_card(c1, "Assigned Users (Filtered)", f"{len(assigned_base):,}", f"Free Delivery: {n_fd:,} | Control: {n_ctrl:,}")
    _render_kpi_card(
        c2,
        "Zero-Order Night Users",
        f"{int((f_users['night_orders_since_launch'] == 0).sum()):,}",
        "Preserved in denominator",
        "All assigned users are kept in the denominator to avoid survivorship bias.",
    )
    _render_kpi_card(
        c3,
        "Fixed Store Cost Treatment",
        "₹2,097,600 (Service Total)",
        "Excluded from arm causal diff",
        "₹2,300/store-night is shared capacity; variable CM is used for arm comparison.",
    )

    if len(exp_groups) < 2:
        st.warning("Select both `free_delivery` and `control` in the sidebar to compare experiment arms.")
        return

    if is_default_exp_scope:
        # Display exact 5,000-rep bootstrap & z-test results from Phase 3
        st.subheader("Primary Experiment Outcomes (5,000 User-Level Bootstrap Replicates)")
        conv_row = {
            "Metric": "Night Conversion Rate (>=1 night order)",
            "Free Delivery": "21.53%",
            "Control": "21.18%",
            "Diff (95% CI)": "+0.35 pp (-0.43 to +1.14 pp)",
            "Rel Lift": "+1.67%",
            "p-value": "0.3773 (2-prop z)",
            "Verdict": "Inconclusive (NS)",
        }
        label_map = {
            "night_orders_per_user": ("Night Orders / Assigned User", "{:.4f}", "{:+.4f}", "Statistically Significant"),
            "night_aov": ("Night AOV (Cluster Ratio)", "₹{:.2f}", "₹{:+.2f}", "Inconclusive (NS)"),
            "night_gmv_per_user": ("Night GMV / Assigned User", "₹{:.2f}", "₹{:+.2f}", "Statistically Significant"),
            "night_variable_cm_per_user": ("Night Variable CM / Assigned User", "₹{:.2f}", "₹{:+.2f}", "Statistically Significant (Negative)"),
            "day_orders_per_user": ("Day Orders / Assigned User", "{:.4f}", "{:+.4f}", "Inconclusive (NS)"),
            "total_orders_per_user": ("Total Orders / Assigned User", "{:.4f}", "{:+.4f}", "Statistically Significant"),
            "total_variable_cm_per_user": ("Total Variable CM / Assigned User", "₹{:.2f}", "₹{:+.2f}", "Statistically Significant (Negative)"),
        }
        rows = [conv_row]
        for _, r in exp_summary.iterrows():
            if r["metric"] in label_map:
                lbl, fmt_m, fmt_d, verdict = label_map[r["metric"]]
                rows.append(
                    {
                        "Metric": lbl,
                        "Free Delivery": fmt_m.format(r["treatment_mean"]),
                        "Control": fmt_m.format(r["control_mean"]),
                        "Diff (95% CI)": f"{fmt_d.format(r['abs_diff'])} ({fmt_d.format(r['ci_low'])} to {fmt_d.format(r['ci_high'])})",
                        "Rel Lift": f"{r['rel_lift_pct']:+.2f}%",
                        "p-value": f"{r['p_value_bootstrap']:.4f}",
                        "Verdict": verdict,
                    }
                )
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

        c_left, c_right = st.columns(2)
        with c_left:
            wk_complete = exp_weekly.loc[exp_weekly["is_complete_week"]].copy()
            fig_nov = go.Figure()
            fig_nov.add_trace(
                go.Scatter(
                    x=wk_complete["week"],
                    y=wk_complete["free_delivery_per_user"],
                    name="Free Delivery",
                    mode="lines+markers",
                    line=dict(color=PALETTE["blue"], width=3),
                )
            )
            fig_nov.add_trace(
                go.Scatter(
                    x=wk_complete["week"],
                    y=wk_complete["control_per_user"],
                    name="Control",
                    mode="lines+markers",
                    line=dict(color=PALETTE["muted"], width=3),
                )
            )
            _plotly_layout(fig_nov, height=360, title="Weekly Night Orders / Assigned User (Weeks 1–8)")
            st.plotly_chart(fig_nov, width="stretch")

        with c_right:
            fig_lift = go.Figure()
            fig_lift.add_trace(
                go.Bar(
                    x=wk_complete["week"],
                    y=wk_complete["rel_lift_pct"],
                    marker_color=np.where(wk_complete["p_value"] < 0.05, PALETTE["green"], PALETTE["muted"]),
                    error_y=dict(
                        type="data",
                        symmetric=False,
                        array=wk_complete["rel_ci_high_pct"] - wk_complete["rel_lift_pct"],
                        arrayminus=wk_complete["rel_lift_pct"] - wk_complete["rel_ci_low_pct"],
                    ),
                    text=[f"{v:+.1f}%" for v in wk_complete["rel_lift_pct"]],
                    textposition="outside",
                )
            )
            fig_lift.add_hline(y=0, line_dash="dash", line_color=PALETTE["muted"])
            _plotly_layout(fig_lift, height=360, title="Weekly Relative Lift % (Slope: -4.26 pp/wk, p = 0.0022)")
            st.plotly_chart(fig_lift, width="stretch")

        st.info("Nov 23 (Partial): Reported separately as a 1-day partial observation with 0 delivered night orders in both arms (not a 9th complete week).")

        with st.expander("Baseline Balance & Randomisation Checks (42,000 Assigned Users)"):
            fig_smd = px.scatter(
                exp_randomisation,
                x="smd",
                y="feature",
                color=(exp_randomisation["p_value"] < 0.05).map({True: "p < 0.05 (small |SMD|)", False: "Balanced (p >= 0.05)"}),
                color_discrete_map={"p < 0.05 (small |SMD|)": PALETTE["amber"], "Balanced (p >= 0.05)": PALETTE["green"]},
                labels={"smd": "Standardized Mean Difference", "feature": "Baseline Covariate"},
            )
            fig_smd.add_vrect(x0=-0.10, x1=0.10, fillcolor=PALETTE["green"], opacity=0.08, line_width=0)
            fig_smd.add_vline(x=0, line_color=PALETTE["muted"])
            _plotly_layout(fig_smd, height=340, title="Baseline Balance (All |SMD| <= 0.031)")
            st.plotly_chart(fig_smd, width="stretch")
            st.dataframe(exp_randomisation.round(4), width="stretch", hide_index=True)
    else:
        # Dynamic filtered user-level experiment view (preserving zero-order assigned users!)
        st.info("Filtered Experiment View: Recomputing user-level metrics dynamically over the selected filters while preserving all zero-order assigned users in the selected cities.")
        sl_filt = f_orders.loc[f_orders["is_since_launch"]]
        n_agg = (
            sl_filt.loc[sl_filt["is_night"]]
            .groupby("customer_id", as_index=False)
            .agg(
                night_orders=("order_id", "count"),
                night_gmv=("gmv", "sum"),
                night_var_cm=("variable_contribution", "sum"),
            )
        )
        d_agg = (
            sl_filt.loc[~sl_filt["is_night"]]
            .groupby("customer_id", as_index=False)
            .agg(day_orders=("order_id", "count"))
        )
        u_dyn = (
            assigned_base.merge(n_agg, on="customer_id", how="left")
            .merge(d_agg, on="customer_id", how="left")
            .fillna(0.0)
        )
        u_dyn["night_conv"] = (u_dyn["night_orders"] > 0).astype(float)

        is_t = u_dyn["experiment_group"] == "free_delivery"
        dyn_rows = []
        for col, label in [
            ("night_conv", "Night Conversion Rate"),
            ("night_orders", "Night Orders / Assigned User"),
            ("night_gmv", "Night GMV / Assigned User"),
            ("night_var_cm", "Night Variable CM / Assigned User"),
            ("day_orders", "Day Orders / Assigned User"),
        ]:
            tv = u_dyn.loc[is_t, col].to_numpy(dtype=float)
            cv = u_dyn.loc[~is_t, col].to_numpy(dtype=float)
            _, p_val = stats.ttest_ind(tv, cv, equal_var=False)
            tm, cm = float(tv.mean()), float(cv.mean())
            lift = (tm - cm) / cm * 100.0 if cm != 0 else np.nan
            dyn_rows.append(
                {
                    "Metric": label,
                    "Free Delivery": round(tm, 4),
                    "Control": round(cm, 4),
                    "Diff": round(tm - cm, 4),
                    "Rel Lift %": round(lift, 2) if not np.isnan(lift) else np.nan,
                    "Welch p-value": round(float(p_val), 4),
                    "Verdict": "Significant (p < 0.05)" if p_val < 0.05 else "Inconclusive (NS)",
                }
            )
        st.dataframe(pd.DataFrame(dyn_rows), width="stretch", hide_index=True)


def render_customer_behaviour(f_orders: pd.DataFrame, customers: pd.DataFrame) -> None:
    st.header("Customer Behaviour")
    st.caption("Night repeat behaviour, new (1-order) vs. repeat (2+ order) night customers, daytime cross-ordering, and order frequency distribution.")

    sl = f_orders.loc[f_orders["is_since_launch"]]
    if sl.empty:
        st.warning("Select post-launch weeks (W09–W16) to analyze Night Owl customer behaviour.")
        return

    cust_night = (
        sl.loc[sl["is_night"]]
        .groupby("customer_id", as_index=False)
        .agg(night_orders=("order_id", "count"), night_gmv=("gmv", "sum"))
    )
    cust_day = (
        sl.loc[~sl["is_night"]]
        .groupby("customer_id", as_index=False)
        .agg(day_orders=("order_id", "count"))
    )
    cust_all = cust_night.merge(cust_day, on="customer_id", how="outer").fillna(0)
    cust_all["night_orders"] = cust_all["night_orders"].astype(int)
    cust_all["day_orders"] = cust_all["day_orders"].astype(int)
    cust_all["segment"] = np.where(
        cust_all["night_orders"] >= 2,
        "Repeat Night (2+ orders)",
        np.where(cust_all["night_orders"] == 1, "Single-Order Night (1 order)", "Day-Only Customer"),
    )

    night_only_cust = cust_all.loc[cust_all["night_orders"] >= 1]
    n_night_cust = len(night_only_cust)
    n_repeat = int((night_only_cust["night_orders"] >= 2).sum())
    repeat_pct = (n_repeat / n_night_cust * 100.0) if n_night_cust else 0.0
    day_among_night = float(night_only_cust["day_orders"].mean()) if n_night_cust else 0.0
    day_among_dayonly = float(cust_all.loc[cust_all["night_orders"] == 0, "day_orders"].mean()) if len(cust_all.loc[cust_all["night_orders"] == 0]) else 0.0

    c1, c2, c3, c4 = st.columns(4)
    _render_kpi_card(c1, "Night Customers (1+ order)", f"{n_night_cust:,}", "Since launch (filtered)")
    _render_kpi_card(c2, "Repeat Night Customers (2+)", f"{n_repeat:,}", f"{repeat_pct:.2f}% repeat rate")
    _render_kpi_card(c3, "Day Orders / Night Customer", f"{day_among_night:.2f}", f"vs. {day_among_dayonly:.2f} for Day-Only users")
    _render_kpi_card(
        c4,
        "Night-Ordered Share of Repeat Volume",
        f"{night_only_cust.loc[night_only_cust['night_orders'] >= 2, 'night_orders'].sum() / max(1, night_only_cust['night_orders'].sum()) * 100:.1f}%",
        "Concentration of night orders in repeaters",
    )

    col_a, col_b = st.columns(2)
    with col_a:
        seg_df = cust_all.groupby("segment", as_index=False).agg(
            customers=("customer_id", "count"),
            avg_day_orders=("day_orders", "mean"),
        )
        fig_seg = px.bar(
            seg_df,
            x="segment",
            y="customers",
            color="segment",
            text_auto=",",
            color_discrete_sequence=[PALETTE["muted"], PALETTE["blue"], PALETTE["amber"]],
            labels={"segment": "Customer Segment", "customers": "Customers"},
        )
        fig_seg.update_layout(showlegend=False)
        _plotly_layout(fig_seg, height=350, title="Customer Mix: Single vs. Repeat Night vs. Day-Only")
        st.plotly_chart(fig_seg, width="stretch")

    with col_b:
        if n_night_cust > 0:
            freq_dist = (
                night_only_cust["night_orders"]
                .clip(upper=10)
                .value_counts()
                .sort_index()
                .reset_index()
            )
            freq_dist.columns = ["night_orders_bucket", "customers"]
            freq_dist["bucket_label"] = freq_dist["night_orders_bucket"].astype(str).replace({"10": "10+"})
            fig_hist = px.bar(
                freq_dist,
                x="bucket_label",
                y="customers",
                color_discrete_sequence=[PALETTE["blue"]],
                text_auto=",",
                labels={"bucket_label": "Delivered Night Orders per Customer", "customers": "Customers"},
            )
            _plotly_layout(fig_hist, height=350, title="Night Order-Frequency Distribution (Active Night Users)")
            st.plotly_chart(fig_hist, width="stretch")

    st.dataframe(
        cust_all.groupby("segment", as_index=False).agg(
            customers=("customer_id", "count"),
            total_night_orders=("night_orders", "sum"),
            avg_night_orders=("night_orders", "mean"),
            total_day_orders=("day_orders", "sum"),
            avg_day_orders=("day_orders", "mean"),
        ).round(2),
        width="stretch",
        hide_index=True,
    )


def render_data_quality(
    cleaning_audit: pd.DataFrame,
    question_answers: pd.DataFrame,
    refunds: pd.DataFrame,
) -> None:
    st.header("Data Quality, Cleaning Audit & 12-Question Verification")
    st.caption("Full lineage from 340,249 raw order rows to 316,981 cleaned delivered orders and 10,005 linked refund rows.")

    audit_map = cleaning_audit.set_index("step")
    raw_rows = int(audit_map.loc["normalize_timestamps", "rows_before"])
    utc_rows = int(audit_map.loc["normalize_timestamps", "rows_affected"])
    dupes_removed = int(audit_map.loc["deduplicate_orders", "rows_affected"])
    test_removed = int(audit_map.loc["exclude_test_orders", "rows_affected"])
    delivered_rows = int(audit_map.loc["retain_delivered_orders", "rows_after"])
    refund_rows = int(audit_map.loc["extract_refund_transactions", "rows_after"])

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    _render_kpi_card(c1, "Raw Order Rows", f"{raw_rows:,}", "orders.csv")
    _render_kpi_card(c2, "UTC Fixed", f"{utc_rows:,}", "legacy_pos -> IST")
    _render_kpi_card(c3, "Dupes Removed", f"{dupes_removed:,}", "by order_id")
    _render_kpi_card(c4, "Test Excluded", f"{test_removed:,}", "917 raw rows")
    _render_kpi_card(c5, "Refunds Linked", f"{refund_rows:,}", "100% matched -R")
    _render_kpi_card(c6, "Delivered Clean", f"{delivered_rows:,}", "Analytical base")

    st.subheader("Stage-by-Stage Cleaning Audit")
    st.dataframe(cleaning_audit, width="stretch", hide_index=True)

    st.subheader("12 Business Questions — Validated Answer Table (Python == SQL)")
    st.dataframe(question_answers, width="stretch", hide_index=True)


def main() -> None:
    st.set_page_config(
        page_title="Zippto Night Owl — Analytics & Experiment Hub",
        page_icon="🦉",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _inject_theme_css()

    missing = _check_required_files()
    if missing:
        st.error(
            "Required cleaned dataset or configuration files are missing:\n\n"
            + "\n".join(f"- `{p}`" for p in missing)
            + "\n\nRun Phase 1 (`python -m src.cleaning`) and Phase 2 (`python -m src.finance` and `python -m src.questions`) to generate them."
        )
        st.stop()

    data = load_dashboard_data()
    orders: pd.DataFrame = data["orders"]  # type: ignore[assignment]
    store_nights: pd.DataFrame = data["store_nights"]  # type: ignore[assignment]
    user_exp: pd.DataFrame = data["user_exp"]  # type: ignore[assignment]

    with st.sidebar:
        st.title("🦉 Zippto Night Owl")
        st.caption("India AI Open · Business Intelligence")
        page = st.radio(
            "Navigation",
            [
                "Executive Overview",
                "Unit Economics",
                "City Intelligence",
                "Time Analysis",
                "Experiment Lab",
                "Customer Behaviour",
                "Data Quality",
            ],
        )

        st.divider()
        st.subheader("Global Filters")
        cities = st.multiselect(
            "City",
            ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"],
            default=["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"],
        )
        hour_bands = st.multiselect(
            "Hour Band (IST)",
            HOUR_BAND_ORDER,
            default=HOUR_BAND_ORDER,
        )
        period_preset = st.radio(
            "Week Preset",
            ["All Data (W01–W16 + Nov 23)", "Since Launch (W09–W16 + Nov 23)", "Pre-Launch (W01–W08)", "Custom"],
            index=0,
        )
        if period_preset == "All Data (W01–W16 + Nov 23)":
            default_weeks = WEEK_OPTIONS
        elif period_preset == "Since Launch (W09–W16 + Nov 23)":
            default_weeks = SINCE_LAUNCH_WEEKS
        elif period_preset == "Pre-Launch (W01–W08)":
            default_weeks = PRE_LAUNCH_WEEKS
        else:
            default_weeks = WEEK_OPTIONS

        weeks = st.multiselect(
            "Weeks",
            WEEK_OPTIONS,
            default=default_weeks,
        )
        exp_groups = st.multiselect(
            "Experiment Group",
            ["free_delivery", "control"],
            default=["free_delivery", "control"],
        )

    f_orders, f_sn, f_users = apply_filters(
        orders=orders,
        store_nights=store_nights,
        user_exp=user_exp,
        cities=cities,
        hour_bands=hour_bands,
        weeks=weeks,
        exp_groups=exp_groups,
    )

    if page == "Executive Overview":
        render_executive_overview(f_orders, f_sn, hour_bands, exp_groups)
    elif page == "Unit Economics":
        render_unit_economics(f_orders, f_sn, hour_bands, exp_groups)
    elif page == "City Intelligence":
        render_city_intelligence(f_orders, f_sn, data["stores"], hour_bands, exp_groups)  # type: ignore[arg-type]
    elif page == "Time Analysis":
        render_time_analysis(f_orders, f_sn, hour_bands, exp_groups)
    elif page == "Experiment Lab":
        render_experiment_lab(
            f_orders=f_orders,
            f_users=f_users,
            exp_assign=data["exp_assign"],  # type: ignore[arg-type]
            customers=data["customers"],  # type: ignore[arg-type]
            exp_randomisation=data["exp_randomisation"],  # type: ignore[arg-type]
            exp_summary=data["exp_summary"],  # type: ignore[arg-type]
            exp_weekly=data["exp_weekly"],  # type: ignore[arg-type]
            cities=cities,
            hour_bands=hour_bands,
            weeks=weeks,
            exp_groups=exp_groups,
        )
    elif page == "Customer Behaviour":
        render_customer_behaviour(f_orders, data["customers"])  # type: ignore[arg-type]
    elif page == "Data Quality":
        render_data_quality(data["cleaning_audit"], data["question_answers"], data["refunds"])  # type: ignore[arg-type]


if __name__ == "__main__":
    main()
