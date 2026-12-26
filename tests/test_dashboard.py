"""Tests for the Phase 4 Streamlit dashboard (`app.py`)."""

from __future__ import annotations

import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

import app as dashboard_app

APP_PATH = str(Path(__file__).resolve().parents[1] / "app.py")


class TestDashboard(unittest.TestCase):
    """Verify data loading, filters, DuckDB drill-down, and all 7 Streamlit pages."""

    def test_required_files_present(self) -> None:
        self.assertEqual(dashboard_app._check_required_files(), [])

    def test_filters_preserve_zero_order_store_nights_and_users(self) -> None:
        data = dashboard_app.load_dashboard_data()
        orders = data["orders"]
        sn = data["store_nights"]
        ue = data["user_exp"]

        # Default all filters
        f_ord, f_sn, f_u = dashboard_app.apply_filters(
            orders,
            sn,
            ue,
            cities=["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"],
            hour_bands=dashboard_app.HOUR_BAND_ORDER,
            weeks=dashboard_app.WEEK_OPTIONS,
            exp_groups=["free_delivery", "control"],
        )
        self.assertEqual(len(f_ord), 316_981)
        self.assertEqual(len(f_sn), 912)
        self.assertEqual(int(f_sn["is_zero_order_night"].sum()), 16)
        self.assertEqual(len(f_u), 42_000)

        # Single city filter still preserves zero-order nights & users in that city
        f_ord_b, f_sn_b, f_u_b = dashboard_app.apply_filters(
            orders,
            sn,
            ue,
            cities=["Bengaluru"],
            hour_bands=dashboard_app.HOUR_BAND_ORDER,
            weeks=dashboard_app.SINCE_LAUNCH_WEEKS,
            exp_groups=["free_delivery", "control"],
        )
        self.assertEqual(len(f_sn_b), 228)
        self.assertEqual(int(f_sn_b["is_zero_order_night"].sum()), 4)
        self.assertEqual(len(f_u_b), 7119 + 7255)
        self.assertTrue((f_ord_b["city"] == "Bengaluru").all())

    def test_all_pages_and_filters_render_without_exception(self) -> None:
        at = AppTest.from_file(APP_PATH, default_timeout=60)
        at.run()
        self.assertFalse(at.exception, f"Default Executive Overview failed: {at.exception}")

        pages = [
            "Executive Overview",
            "Unit Economics",
            "City Intelligence",
            "Time Analysis",
            "Experiment Lab",
            "Customer Behaviour",
            "Data Quality",
        ]
        for page_name in pages:
            at.sidebar.radio[0].set_value(page_name).run()
            self.assertFalse(at.exception, f"Page '{page_name}' raised exception: {at.exception}")

        # Test global filter interactions on Experiment Lab and City Intelligence
        at.sidebar.multiselect[0].set_value(["Bengaluru"]).run()  # City filter
        self.assertFalse(at.exception, f"City filter failed: {at.exception}")

        at.sidebar.radio[0].set_value("Experiment Lab").run()
        self.assertFalse(at.exception, f"Filtered Experiment Lab failed: {at.exception}")

        at.sidebar.radio[0].set_value("City Intelligence").run()
        self.assertFalse(at.exception, f"Filtered City Intelligence failed: {at.exception}")

        # Reset city filter and test Day-only hour band filter
        at.sidebar.multiselect[0].set_value(["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]).run()
        at.sidebar.multiselect[1].set_value(["12:00-17:59", "18:00-23:59"]).run()
        at.sidebar.radio[0].set_value("Unit Economics").run()
        self.assertFalse(at.exception, f"Day-only Unit Economics failed: {at.exception}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
