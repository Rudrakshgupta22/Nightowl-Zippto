"""Compute and cross-validate all 12 business questions in Python and SQLite."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

from src.finance import FinancialModelOutput, Phase2Inputs, load_phase2_inputs, run_financial_engine


def _split_sql_statements(sql_text: str) -> Dict[str, str]:
    """Extract `-- Q<n>:` queries from `sql/03_questions.sql` keyed by `Q1`..`Q12`."""
    queries: Dict[str, List[str]] = {}
    current_key: str | None = None
    for line in sql_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("-- Q") and ":" in stripped:
            current_key = stripped.split(":", 1)[0].replace("--", "").strip()
            queries[current_key] = []
        elif current_key is not None:
            queries[current_key].append(line)
    return {k: "\n".join(v).strip() for k, v in queries.items()}


def run_sql_phase2(
    inputs: Phase2Inputs,
    margin_sql_path: str | Path = "sql/02_margin.sql",
    questions_sql_path: str | Path = "sql/03_questions.sql",
) -> Dict[str, pd.DataFrame]:
    """Execute `sql/02_margin.sql` and `sql/03_questions.sql` in an in-memory SQLite DB."""
    conn = sqlite3.connect(":memory:")
    try:
        inputs.orders_delivered.to_sql("orders_delivered", conn, index=False)
        inputs.refund_transactions.to_sql("refund_transactions", conn, index=False)
        inputs.stores.to_sql("stores", conn, index=False)
        inputs.riders.to_sql("riders", conn, index=False)
        inputs.customers.to_sql("customers", conn, index=False)
        inputs.experiment_assignment.to_sql("experiment_assignment", conn, index=False)
        inputs.cost_rider_by_hour.to_sql("cost_rider_by_hour", conn, index=False)
        inputs.cleaning_audit.to_sql("cleaning_audit", conn, index=False)
        pd.DataFrame([inputs.cost_sheet]).to_sql("cost_parameters", conn, index=False)

        margin_sql = Path(margin_sql_path).read_text(encoding="utf-8")
        conn.executescript(margin_sql)

        q_sql = Path(questions_sql_path).read_text(encoding="utf-8")
        q_map = _split_sql_statements(q_sql)

        results: Dict[str, pd.DataFrame] = {}
        for q_id, stmt in q_map.items():
            results[q_id] = pd.read_sql_query(stmt, conn)

        # Also capture SQL margin tables for reconciliation checks
        results["_store_night_calendar"] = pd.read_sql_query("SELECT * FROM store_night_calendar", conn)
        results["_city_night_profitability"] = pd.read_sql_query("SELECT * FROM city_night_profitability", conn)
        results["_hour_band_profitability"] = pd.read_sql_query("SELECT * FROM hour_band_profitability", conn)
        return results
    finally:
        conn.close()


def compute_python_answers(
    inputs: Phase2Inputs,
    model: FinancialModelOutput,
) -> Dict[str, Any]:
    """Compute all 12 business questions directly in Python for independent validation."""
    orders = model.order_financials
    sl = orders.loc[orders["is_since_launch"]]
    night_sl = sl.loc[sl["is_night"]]
    day_sl = sl.loc[~sl["is_night"]]

    # Q1
    q1_delivered = int(len(orders))

    # Q2
    q2_city = (
        sl.groupby("city", as_index=False)[["gmv", "refund_gmv", "net_gmv"]]
        .sum()
        .sort_values("net_gmv", ascending=False)
        .reset_index(drop=True)
    )

    # Q3
    q3_night_share = float(sl["is_night"].mean() * 100.0)

    # Q4
    q4_aov_night = float(night_sl["gmv"].mean())
    q4_aov_day = float(day_sl["gmv"].mean())

    # Q5
    q5_ontime_night = float(night_sl["is_on_time"].mean() * 100.0)
    q5_ontime_day = float(day_sl["is_on_time"].mean() * 100.0)

    # Q6
    nvd = model.night_vs_day.set_index("segment")
    q6_cm_night = float(nvd.loc["Night (00:00-03:59 IST)", "cm_per_order"])
    q6_cm_day = float(nvd.loc["Day (04:00-23:59 IST)", "cm_per_order"])

    # Q7
    worst_city_row = model.city_night_profitability.sort_values("cm_per_order").iloc[0]
    q7_city = str(worst_city_row["city"])
    q7_cm = float(worst_city_row["cm_per_order"])

    # Q8
    night_cust_counts = night_sl.groupby("customer_id").size()
    q8_repeat_rate = float((night_cust_counts >= 2).mean() * 100.0)
    q8_repeat_customers = int((night_cust_counts >= 2).sum())
    q8_total_night_customers = int(len(night_cust_counts))

    # Q9
    q9_refund_night = float(night_sl["refund_gmv"].abs().sum() / night_sl["gmv"].sum() * 100.0)
    q9_refund_day = float(day_sl["refund_gmv"].abs().sum() / day_sl["gmv"].sum() * 100.0)

    # Q10 & Q11
    audit = inputs.cleaning_audit.set_index("step")
    q10_dupes = int(audit.loc["deduplicate_orders", "rows_affected"])
    q11_utc = int(audit.loc["normalize_timestamps", "rows_affected"])

    # Q12
    exp_u = model.user_experiment_metrics.groupby("experiment_group")["night_orders_since_launch"].agg(
        ["count", "sum", "mean"]
    )
    q12_fd = float(exp_u.loc["free_delivery", "mean"])
    q12_ctrl = float(exp_u.loc["control", "mean"])
    q12_lift = float((q12_fd - q12_ctrl) / q12_ctrl * 100.0)

    return {
        "Q1": q1_delivered,
        "Q2": q2_city,
        "Q3": q3_night_share,
        "Q4": {"night": q4_aov_night, "day": q4_aov_day},
        "Q5": {"night": q5_ontime_night, "day": q5_ontime_day},
        "Q6": {"night": q6_cm_night, "day": q6_cm_day},
        "Q7": {"city": q7_city, "cm_per_order": q7_cm},
        "Q8": {
            "repeat_rate_pct": q8_repeat_rate,
            "repeat_customers": q8_repeat_customers,
            "total_night_customers": q8_total_night_customers,
        },
        "Q9": {"night": q9_refund_night, "day": q9_refund_day},
        "Q10": q10_dupes,
        "Q11": q11_utc,
        "Q12": {"free_delivery": q12_fd, "control": q12_ctrl, "lift_pct": q12_lift},
    }


def build_answer_table(
    py_ans: Dict[str, Any],
    sql_res: Dict[str, pd.DataFrame],
) -> pd.DataFrame:
    """Build and reconcile the 12-row Question Answer Table across Python and SQL."""
    # Verify exact parity before declaring VALIDATED
    assert int(sql_res["Q1"].iloc[0, 0]) == py_ans["Q1"]

    sql_q2 = sql_res["Q2"].set_index("city")["net_gmv"]
    for _, row in py_ans["Q2"].iterrows():
        assert abs(float(sql_q2.loc[row["city"]]) - float(row["net_gmv"])) < 0.02

    assert abs(float(sql_res["Q3"].iloc[0]["night_share_pct"]) - py_ans["Q3"]) < 1e-3

    sql_q4 = sql_res["Q4"].set_index("segment")["aov_gmv"]
    assert abs(float(sql_q4.loc["Night"]) - py_ans["Q4"]["night"]) < 0.02
    assert abs(float(sql_q4.loc["Day"]) - py_ans["Q4"]["day"]) < 0.02

    sql_q5 = sql_res["Q5"].set_index("segment")["on_time_pct"]
    assert abs(float(sql_q5.loc["Night"]) - py_ans["Q5"]["night"]) < 1e-3
    assert abs(float(sql_q5.loc["Day"]) - py_ans["Q5"]["day"]) < 1e-3

    sql_q6 = sql_res["Q6"].set_index("segment")["cm_per_order"]
    assert abs(float(sql_q6.loc["Night"]) - py_ans["Q6"]["night"]) < 0.02
    assert abs(float(sql_q6.loc["Day"]) - py_ans["Q6"]["day"]) < 0.02

    assert str(sql_res["Q7"].iloc[0]["city"]) == py_ans["Q7"]["city"]
    assert abs(float(sql_res["Q7"].iloc[0]["cm_per_order"]) - py_ans["Q7"]["cm_per_order"]) < 0.02

    assert abs(float(sql_res["Q8"].iloc[0]["night_repeat_rate_pct"]) - py_ans["Q8"]["repeat_rate_pct"]) < 1e-3

    sql_q9 = sql_res["Q9"].set_index("segment")["refund_rate_pct"]
    assert abs(float(sql_q9.loc["Night"]) - py_ans["Q9"]["night"]) < 1e-3
    assert abs(float(sql_q9.loc["Day"]) - py_ans["Q9"]["day"]) < 1e-3

    assert int(sql_res["Q10"].iloc[0, 0]) == py_ans["Q10"]
    assert int(sql_res["Q11"].iloc[0, 0]) == py_ans["Q11"]

    sql_q12 = sql_res["Q12"].iloc[0]
    assert abs(float(sql_q12["free_delivery_orders_per_user"]) - py_ans["Q12"]["free_delivery"]) < 1e-5
    assert abs(float(sql_q12["control_orders_per_user"]) - py_ans["Q12"]["control"]) < 1e-5
    assert abs(float(sql_q12["lift_pct"]) - py_ans["Q12"]["lift_pct"]) < 1e-3

    q2_str = "; ".join(
        f"{i + 1}. {r['city']}: ₹{r['net_gmv']:,.2f}"
        for i, (_, r) in enumerate(py_ans["Q2"].iterrows())
    )

    rows = [
        (1, "Delivered orders after cleaning (all 16 weeks)", f"{py_ans['Q1']:,}", "orders", "sql/03_questions.sql#Q1", "PASS (Python == SQL)"),
        (2, "Net GMV by city since launch (ranked)", q2_str, "INR", "sql/03_questions.sql#Q2", "PASS (Python == SQL)"),
        (3, "Night order share since launch", f"{py_ans['Q3']:.2f}%", "%", "sql/03_questions.sql#Q3", "PASS (Python == SQL)"),
        (4, "Average order value (GMV) since launch (Night / Day)", f"Night: ₹{py_ans['Q4']['night']:,.2f} | Day: ₹{py_ans['Q4']['day']:,.2f}", "INR / order", "sql/03_questions.sql#Q4", "PASS (Python == SQL)"),
        (5, "On-time delivery % since launch (Night / Day)", f"Night: {py_ans['Q5']['night']:.2f}% | Day: {py_ans['Q5']['day']:.2f}%", "%", "sql/03_questions.sql#Q5", "PASS (Python == SQL)"),
        (6, "Contribution margin per order since launch (Night / Day)", f"Night: -₹{abs(py_ans['Q6']['night']):,.2f} | Day: ₹{py_ans['Q6']['day']:,.2f}", "INR / order", "sql/03_questions.sql#Q6", "PASS (Python == SQL)"),
        (7, "City with most negative CM per night order", f"{py_ans['Q7']['city']} (-₹{abs(py_ans['Q7']['cm_per_order']):,.2f})", "INR / night order", "sql/03_questions.sql#Q7", "PASS (Python == SQL)"),
        (8, "Night repeat rate (2+ night orders / 1+ night orders)", f"{py_ans['Q8']['repeat_rate_pct']:.2f}% ({py_ans['Q8']['repeat_customers']:,} / {py_ans['Q8']['total_night_customers']:,})", "%", "sql/03_questions.sql#Q8", "PASS (Python == SQL)"),
        (9, "Refund rate since launch (Night / Day)", f"Night: {py_ans['Q9']['night']:.2f}% | Day: {py_ans['Q9']['day']:.2f}%", "%", "sql/03_questions.sql#Q9", "PASS (Python == SQL)"),
        (10, "Duplicate order rows removed", f"{py_ans['Q10']:,}", "rows", "sql/03_questions.sql#Q10", "PASS (Python == SQL)"),
        (11, "Raw rows stamped in UTC", f"{py_ans['Q11']:,}", "rows", "sql/03_questions.sql#Q11", "PASS (Python == SQL)"),
        (12, "Experiment night orders per assigned user & % lift", f"Free delivery: {py_ans['Q12']['free_delivery']:.4f} | Control: {py_ans['Q12']['control']:.4f} | Lift: +{py_ans['Q12']['lift_pct']:.2f}%", "orders / user, %", "sql/03_questions.sql#Q12", "PASS (Python == SQL)"),
    ]
    return pd.DataFrame(
        rows,
        columns=[
            "Question number",
            "Business question",
            "Answer",
            "Unit",
            "SQL query reference",
            "Validation status",
        ],
    )


if __name__ == "__main__":
    inputs = load_phase2_inputs()
    model = run_financial_engine()
    py_ans = compute_python_answers(inputs, model)
    sql_res = run_sql_phase2(inputs)
    answer_df = build_answer_table(py_ans, sql_res)
    answer_df.to_csv("data/cleaned/question_answers.csv", index=False)
    print(answer_df.to_string(index=False))
