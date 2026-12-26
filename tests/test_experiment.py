"""Unit and integration tests for Phase 3 experiment analysis (M4)."""

from __future__ import annotations

import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.experiment import (
    analyze_conversion,
    bootstrap_mean_diff,
    bootstrap_ratio_diff,
    run_experiment_analysis,
)


class TestExperimentUnit(unittest.TestCase):
    """Unit tests on synthetic experiment data and bootstrap mechanics."""

    def test_conversion_and_zero_order_retention(self) -> None:
        df = pd.DataFrame(
            {
                "customer_id": ["C1", "C2", "C3", "C4"],
                "experiment_group": ["free_delivery", "free_delivery", "control", "control"],
                "night_orders": [3, 0, 1, 0],
                "night_converted": [1, 0, 1, 0],
            }
        )
        res = analyze_conversion(df)
        self.assertEqual(res["treatment_n"], 2)
        self.assertEqual(res["control_n"], 2)
        self.assertAlmostEqual(res["treatment_rate"], 0.5)
        self.assertAlmostEqual(res["control_rate"], 0.5)
        self.assertAlmostEqual(res["abs_diff_pp"], 0.0)
        self.assertAlmostEqual(res["p_value"], 1.0)

    def test_bootstrap_reproducibility_and_ci_bounds(self) -> None:
        t = np.array([0.0, 1.0, 2.0, 0.0, 3.0, 1.0, 0.0, 2.0])
        c = np.array([0.0, 0.0, 1.0, 0.0, 1.0, 0.0, 0.0, 1.0])
        r1 = bootstrap_mean_diff("test_freq", t, c, n_reps=500, seed=42)
        r2 = bootstrap_mean_diff("test_freq", t, c, n_reps=500, seed=42)

        self.assertEqual(r1.ci_low, r2.ci_low)
        self.assertEqual(r1.ci_high, r2.ci_high)
        self.assertEqual(r1.p_value_bootstrap, r2.p_value_bootstrap)
        self.assertLessEqual(r1.ci_low, r1.abs_diff)
        self.assertGreaterEqual(r1.ci_high, r1.abs_diff)
        self.assertLessEqual(r1.rel_ci_low_pct, r1.rel_lift_pct)
        self.assertGreaterEqual(r1.rel_ci_high_pct, r1.rel_lift_pct)

    def test_cluster_bootstrap_ratio_aov(self) -> None:
        # User 1 has 1 order of 100; User 2 has 3 orders totaling 600 -> cluster AOV = 700/4 = 175
        t_num = np.array([100.0, 600.0, 300.0])
        t_den = np.array([1.0, 3.0, 1.0])
        c_num = np.array([200.0, 200.0, 200.0])
        c_den = np.array([1.0, 1.0, 1.0])
        res = bootstrap_ratio_diff("aov", t_num, t_den, c_num, c_den, n_reps=300, seed=99)
        self.assertAlmostEqual(res.treatment_mean, 200.0)
        self.assertAlmostEqual(res.control_mean, 200.0)
        self.assertLessEqual(res.ci_low, res.abs_diff)
        self.assertGreaterEqual(res.ci_high, res.abs_diff)


class TestExperimentIntegration(unittest.TestCase):
    """Integration tests against the full 42,000-user Zippto Night Owl experiment."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.res = run_experiment_analysis(
            output_dir=None,
            charts_dir=None,
            n_reps=5000,
        )

    def test_denominators_and_zero_order_users(self) -> None:
        u = self.res["user_df"]
        self.assertEqual(len(u), 42_000)
        alloc = self.res["randomisation"]["allocation"]
        self.assertEqual(alloc["free_delivery_n"], 21_098)
        self.assertEqual(alloc["control_n"], 20_902)
        self.assertGreater((u["night_orders"] == 0).sum(), 30_000)

    def test_pre_launch_balance_checks(self) -> None:
        rand = self.res["randomisation"]
        self.assertGreater(rand["allocation"]["p_value"], 0.05)
        self.assertGreater(rand["city_p_value"], 0.05)
        bal = rand["balance_table"].set_index("feature")
        # All SMDs should be small (< 0.05)
        self.assertTrue((bal["smd"].abs() < 0.05).all())

    def test_conversion_frequency_aov_margin_metrics(self) -> None:
        conv = self.res["conversion"]
        self.assertEqual(conv["treatment_converted"] + conv["control_converted"], 8_968)
        self.assertAlmostEqual(conv["abs_diff_pp"], (conv["treatment_rate"] - conv["control_rate"]) * 100.0)

        mt = self.res["metrics_table"].set_index("metric")
        # Frequency matches Q12
        freq = mt.loc["night_orders_per_user"]
        self.assertAlmostEqual(freq["treatment_mean"], 15754 / 21098, places=6)
        self.assertAlmostEqual(freq["control_mean"], 13589 / 20902, places=6)
        self.assertTrue(bool(freq["significant_at_05"]))

        # AOV CI brackets observed difference
        aov = mt.loc["night_aov"]
        self.assertLessEqual(aov["ci_low"], aov["abs_diff"])
        self.assertGreaterEqual(aov["ci_high"], aov["abs_diff"])

        # Margin reconciliation with service fixed costs
        sp = self.res["service_profitability"]
        self.assertAlmostEqual(sp["total_store_night_cost"], 2_097_600.0, places=2)
        self.assertAlmostEqual(sp["zero_order_store_night_cost"], 36_800.0, places=2)
        self.assertAlmostEqual(
            sp["allocated_store_night_cost"] + sp["zero_order_store_night_cost"],
            sp["total_store_night_cost"],
            places=2,
        )
        self.assertAlmostEqual(sp["night_net_contribution"], -751_693.0512, places=2)

    def test_weekly_novelty_reconciliation(self) -> None:
        wk = self.res["novelty"]["weekly_table"]
        complete = wk.loc[wk["is_complete_week"]]
        partial = wk.loc[~wk["is_complete_week"]]
        self.assertEqual(len(complete), 8)
        self.assertEqual(len(partial), 1)
        self.assertEqual(int(complete["free_delivery_orders"].sum()), 15_754)
        self.assertEqual(int(complete["control_orders"].sum()), 13_589)
        self.assertEqual(int(partial["free_delivery_orders"].sum()), 0)
        self.assertEqual(int(partial["control_orders"].sum()), 0)
        # Slope should be negative (declining lift)
        self.assertLess(self.res["novelty"]["lift_slope_pct_per_week"], 0.0)

    def test_chart_files_exist(self) -> None:
        expected = [
            "report/charts/experiment_weekly_novelty.png",
            "report/charts/experiment_lift_summary.png",
            "report/charts/experiment_baseline_balance.png",
            "report/charts/experiment_city_night_cm.png",
        ]
        for p in expected:
            self.assertTrue(Path(p).exists(), f"Missing chart: {p}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
