"""Unit, integration, reconciliation, and independent verification tests for Phase 2."""

from __future__ import annotations

import unittest

import pandas as pd

from src.finance import (
    build_order_financials,
    build_store_night_calendar,
    compute_breakeven_orders,
    load_phase2_inputs,
    run_financial_engine,
)
from src.questions import build_answer_table, compute_python_answers, run_sql_phase2


class TestFinanceUnit(unittest.TestCase):
    """Unit tests on manually verified sample orders and edge cases."""

    def test_sample_order_revenue_and_refund_reversal(self) -> None:
        orders = pd.DataFrame(
            {
                "order_id": ["O1", "O2"],
                "customer_id": ["C1", "C2"],
                "store_id": ["SBEN00", "SBEN04"],
                "rider_id": ["R1", "R2"],
                "city": ["Bengaluru", "Bengaluru"],
                "order_date_ist": ["2026-09-28", "2026-09-28"],
                "order_hour_ist": [1, 14],
                "is_night": [True, False],
                "is_since_launch": [True, True],
                "is_on_time": [True, False],
                "gmv": [500.0, 1000.0],
                "discount": [50.0, 0.0],
                "delivery_fee": [0.0, 15.0],
            }
        )
        refunds = pd.DataFrame(
            {
                "order_id": ["O1-R"],
                "parent_order_id": ["O1"],
                "gmv": [-200.0],
                "discount": [0.0],
                "delivery_fee": [0.0],
            }
        )
        rider_schedule = pd.DataFrame(
            {"hour": [1, 14], "rider_cost_per_order": [58.0, 34.0]}
        )
        cost_sheet = {
            "gross_margin_on_goods": 0.22,
            "packaging_cost_per_order": 7.0,
            "night_store_cost_per_store_per_night_inr": 2300.0,
        }

        fin = build_order_financials(orders, refunds, rider_schedule, cost_sheet)

        # Order O1 (night, partial refund -200, discount 50, delivery_fee 0):
        # net_gmv = 500 - 200 = 300
        # gross_goods_contrib = 0.22 * (500 - 50) = 99.0
        # refund_reversal = 0.22 * (-200) = -44.0
        # net_revenue = 99.0 - 44.0 + 0.0 = 55.0
        # var_cm = 55.0 - 58.0 (rider) - 7.0 (pkg) = -10.0
        o1 = fin.set_index("order_id").loc["O1"]
        self.assertAlmostEqual(o1["net_gmv"], 300.0, places=6)
        self.assertAlmostEqual(o1["net_revenue"], 55.0, places=6)
        self.assertAlmostEqual(o1["rider_cost"], 58.0, places=6)
        self.assertAlmostEqual(o1["packaging_cost"], 7.0, places=6)
        self.assertAlmostEqual(o1["variable_contribution"], -10.0, places=6)

        # Order O2 (day, no refund, discount 0, delivery_fee 15):
        # net_revenue = 0.22 * 1000 + 15 = 235.0
        # var_cm = 235.0 - 34.0 - 7.0 = 194.0
        o2 = fin.set_index("order_id").loc["O2"]
        self.assertAlmostEqual(o2["net_revenue"], 235.0, places=6)
        self.assertAlmostEqual(o2["variable_contribution"], 194.0, places=6)

    def test_zero_order_store_nights_retained_and_breakeven_guard(self) -> None:
        orders = pd.DataFrame(
            {
                "order_id": ["O1"],
                "customer_id": ["C1"],
                "store_id": ["SBEN00"],
                "rider_id": ["R1"],
                "city": ["Bengaluru"],
                "order_date_ist": ["2026-09-28"],
                "order_hour_ist": [1],
                "is_night": [True],
                "is_since_launch": [True],
                "is_on_time": [True],
                "gmv": [500.0],
                "discount": [0.0],
                "delivery_fee": [15.0],
                "refund_gmv": [0.0],
                "net_gmv": [500.0],
                "net_revenue": [125.0],
                "rider_cost": [58.0],
                "packaging_cost": [7.0],
                "variable_contribution": [60.0],
            }
        )
        stores = pd.DataFrame(
            {
                "store_id": ["SBEN00", "SBEN01"],
                "city": ["Bengaluru", "Bengaluru"],
                "night_enabled": [True, True],
            }
        )
        cost_sheet = {"night_store_cost_per_store_per_night_inr": 2300.0}
        cal, alloc = build_store_night_calendar(
            orders, stores, cost_sheet, start_date="2026-09-28", end_date="2026-09-29"
        )
        # 2 stores x 2 days = 4 store-nights; 1 active, 3 zero-order
        self.assertEqual(len(cal), 4)
        self.assertEqual(int(cal["is_zero_order_night"].sum()), 3)
        self.assertAlmostEqual(cal["store_night_cost"].sum(), 9200.0)
        self.assertAlmostEqual(cal["unallocated_zero_order_cost"].sum(), 6900.0)
        self.assertAlmostEqual(alloc.loc[0, "allocated_store_cost"], 2300.0)

        # Break-even impossible when variable contribution <= 0
        self.assertEqual(compute_breakeven_orders(2300.0, 0.0), (None, False))
        self.assertEqual(compute_breakeven_orders(2300.0, -5.0), (None, False))
        be, ok = compute_breakeven_orders(2300.0, 50.0)
        self.assertTrue(ok)
        self.assertAlmostEqual(be, 46.0)


class TestFinanceIntegration(unittest.TestCase):
    """Full-dataset reconciliation, SQL parity, and independent verification."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.inputs = load_phase2_inputs()
        cls.model = run_financial_engine(output_dir=None)
        cls.py_ans = compute_python_answers(cls.inputs, cls.model)
        cls.sql_res = run_sql_phase2(cls.inputs)

    def test_rider_and_packaging_cost_assignment(self) -> None:
        fin = self.model.order_financials
        self.assertTrue((fin["packaging_cost"] == 7.0).all())
        night_hours = fin.loc[fin["order_hour_ist"].between(0, 3), "rider_cost"]
        shoulder_hours = fin.loc[fin["order_hour_ist"].isin([4, 5, 22, 23]), "rider_cost"]
        day_hours = fin.loc[fin["order_hour_ist"].between(6, 21), "rider_cost"]
        self.assertTrue((night_hours == 58.0).all())
        self.assertTrue((shoulder_hours == 42.0).all())
        self.assertTrue((day_hours == 34.0).all())

    def test_store_night_calendar_and_zero_order_nights(self) -> None:
        cal = self.model.store_night_calendar
        self.assertEqual(len(cal), 912)
        self.assertAlmostEqual(cal["store_night_cost"].sum(), 912 * 2300.0, places=2)
        self.assertEqual(int(cal["is_zero_order_night"].sum()), 16)
        self.assertAlmostEqual(cal["unallocated_zero_order_cost"].sum(), 16 * 2300.0, places=2)
        self.assertAlmostEqual(
            cal["allocated_store_cost_total"].sum() + cal["unallocated_zero_order_cost"].sum(),
            cal["store_night_cost"].sum(),
            places=2,
        )

    def test_city_store_hour_weighted_reconciliations(self) -> None:
        nvd = self.model.night_vs_day.set_index("segment")
        night_net = float(nvd.loc["Night (00:00-03:59 IST)", "net_contribution"])
        day_net = float(nvd.loc["Day (04:00-23:59 IST)", "net_contribution"])
        total_sl_net = night_net + day_net

        # City night sum == overall night net contribution
        self.assertAlmostEqual(
            self.model.city_night_profitability["net_contribution"].sum(),
            night_net,
            places=2,
        )
        # Store night sum == overall night net contribution
        self.assertAlmostEqual(
            self.model.store_night_summary["net_contribution"].sum(),
            night_net,
            places=2,
        )
        # Hour-band sum (including unallocated zero-order row) == overall since-launch net contribution
        self.assertAlmostEqual(
            self.model.hour_band_profitability["net_contribution"].sum(),
            total_sl_net,
            places=2,
        )
        # Weighted CM/order across cities == overall night CM/order
        c_night = self.model.city_night_profitability
        weighted_city_cm = (c_night["cm_per_order"] * c_night["night_orders"]).sum() / c_night[
            "night_orders"
        ].sum()
        self.assertAlmostEqual(
            weighted_city_cm,
            float(nvd.loc["Night (00:00-03:59 IST)", "cm_per_order"]),
            places=6,
        )

    def test_all_12_questions_sql_parity(self) -> None:
        ans_df = build_answer_table(self.py_ans, self.sql_res)
        self.assertEqual(len(ans_df), 12)
        self.assertTrue((ans_df["Validation status"] == "PASS (Python == SQL)").all())

        # Also verify SQL margin tables match Python margin tables
        sql_city = self.sql_res["_city_night_profitability"].sort_values("city").reset_index(drop=True)
        py_city = self.model.city_night_profitability.sort_values("city").reset_index(drop=True)
        self.assertAlmostEqual(
            float(sql_city["net_contribution"].sum()),
            float(py_city["net_contribution"].sum()),
            places=2,
        )

    def test_user_experiment_metrics_denominator_and_reconciliation(self) -> None:
        ue = self.model.user_experiment_metrics
        self.assertEqual(len(ue), 42_000)
        self.assertTrue(ue["customer_id"].is_unique)
        self.assertEqual(int((ue["experiment_group"] == "free_delivery").sum()), 21_098)
        self.assertEqual(int((ue["experiment_group"] == "control").sum()), 20_902)

        sl = self.model.order_financials.loc[self.model.order_financials["is_since_launch"]]
        self.assertEqual(int(ue["night_orders_since_launch"].sum()), int(sl["is_night"].sum()))
        self.assertEqual(int(ue["day_orders_since_launch"].sum()), int((~sl["is_night"]).sum()))
        self.assertAlmostEqual(float(ue["gross_gmv"].sum()), float(sl["gmv"].sum()), places=2)
        self.assertAlmostEqual(float(ue["refunded_gmv"].sum()), float(sl["refund_gmv"].sum()), places=2)
        self.assertAlmostEqual(
            float(ue["variable_contribution"].sum()),
            float(sl["variable_contribution"].sum()),
            places=2,
        )
        self.assertAlmostEqual(
            float(ue["allocated_store_cost"].sum()),
            float(sl["allocated_store_cost"].sum()),
            places=2,
        )

    def test_independent_second_method_verification(self) -> None:
        """Independently verify 3 major financial results without using financial engine summaries."""
        orders = self.inputs.orders_delivered
        refunds = self.inputs.refund_transactions
        rider_map = dict(
            zip(
                self.inputs.cost_rider_by_hour["hour"],
                self.inputs.cost_rider_by_hour["rider_cost_per_order"],
            )
        )
        sl_orders = orders.loc[orders["is_since_launch"]]

        # Method 2 for Result 1: Night since-launch net contribution from aggregate totals
        sl_night = sl_orders.loc[sl_orders["is_night"]]
        sl_night_ref = refunds.loc[refunds["parent_is_since_launch"] & refunds["parent_is_night"]]
        night_net_m2 = (
            0.22 * (sl_night["gmv"].sum() - sl_night["discount"].sum() + sl_night_ref["gmv"].sum())
            + sl_night["delivery_fee"].sum()
            - sl_night["order_hour_ist"].map(rider_map).sum()
            - 7.0 * len(sl_night)
            - 2300.0 * (16 * 57)
        )
        nvd = self.model.night_vs_day.set_index("segment")
        self.assertAlmostEqual(
            night_net_m2,
            float(nvd.loc["Night (00:00-03:59 IST)", "net_contribution"]),
            places=2,
        )

        # Method 2 for Result 2: Day since-launch net contribution from aggregate totals
        sl_day = sl_orders.loc[~sl_orders["is_night"]]
        sl_day_ref = refunds.loc[refunds["parent_is_since_launch"] & (~refunds["parent_is_night"])]
        day_net_m2 = (
            0.22 * (sl_day["gmv"].sum() - sl_day["discount"].sum() + sl_day_ref["gmv"].sum())
            + sl_day["delivery_fee"].sum()
            - sl_day["order_hour_ist"].map(rider_map).sum()
            - 7.0 * len(sl_day)
        )
        self.assertAlmostEqual(
            day_net_m2,
            float(nvd.loc["Day (04:00-23:59 IST)", "net_contribution"]),
            places=2,
        )

        # Method 2 for Result 3: Bengaluru net GMV since launch directly from delivered + parent-attributed refunds
        blr_gmv = sl_orders.loc[sl_orders["city"] == "Bengaluru", "gmv"].sum()
        blr_ref = refunds.loc[
            refunds["parent_is_since_launch"] & (refunds["parent_city"] == "Bengaluru"),
            "gmv",
        ].sum()
        blr_net_gmv_m2 = blr_gmv + blr_ref
        blr_engine = float(
            self.model.city_overall_since_launch.set_index("city").loc["Bengaluru", "net_gmv"]
        )
        self.assertAlmostEqual(blr_net_gmv_m2, blr_engine, places=2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
