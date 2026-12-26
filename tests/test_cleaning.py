"""Unit and integration tests for Phase 1 cleaning pipeline and SQL."""

from __future__ import annotations

import sqlite3
import unittest
from pathlib import Path

import pandas as pd

from src.cleaning import (
    deduplicate_orders,
    exclude_test_orders,
    normalize_timestamps,
    run_cleaning_pipeline,
    split_order_statuses,
    standardize_cities,
)
from src.data_loader import load_raw_data
from src.validation import assert_all_valid, validate_cleaning


class TestCleaningUnit(unittest.TestCase):
    """Unit tests on synthetic edge cases."""

    def test_normalize_timestamps_utc_and_ist(self) -> None:
        df = pd.DataFrame(
            {
                "order_id": ["O1", "O2"],
                "created_at": ["2026-09-27T18:30:00Z", "2026-09-28 00:00:00"],
                "source_system": ["legacy_pos", "app"],
            }
        )
        out, audit = normalize_timestamps(df)
        self.assertEqual(audit.rows_affected, 1)
        self.assertEqual(
            out.loc[0, "created_at_ist"], pd.Timestamp("2026-09-28 00:00:00")
        )
        self.assertEqual(
            out.loc[1, "created_at_ist"], pd.Timestamp("2026-09-28 00:00:00")
        )

    def test_standardize_cities_and_unknown_error(self) -> None:
        df = pd.DataFrame({"city": [" bengaluru ", "Bombay", "Gurgaon", "Hyd"]})
        out, audit = standardize_cities(df)
        self.assertEqual(
            out["city"].tolist(), ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
        )
        self.assertEqual(audit.rows_affected, 4)

        bad = pd.DataFrame({"city": ["Chennai"]})
        with self.assertRaises(ValueError):
            standardize_cities(bad)

    def test_deduplicate_preserves_refund_suffix(self) -> None:
        df = pd.DataFrame(
            {
                "order_id": ["O1", "O1", "O1-R", "O1-R"],
                "status": ["DELIVERED", "DELIVERED", "REFUNDED", "REFUNDED"],
            }
        )
        out, audit = deduplicate_orders(df)
        self.assertEqual(len(out), 2)
        self.assertEqual(audit.rows_affected, 2)
        self.assertEqual(out["order_id"].tolist(), ["O1", "O1-R"])

    def test_exclude_test_orders(self) -> None:
        df = pd.DataFrame(
            {
                "order_id": ["O1", "O2"],
                "status": ["DELIVERED", "DELIVERED"],
                "is_test": [False, True],
            }
        )
        out, audit = exclude_test_orders(df)
        self.assertEqual(out["order_id"].tolist(), ["O1"])
        self.assertEqual(audit.rows_affected, 1)

    def test_split_order_statuses_links_refunds(self) -> None:
        df = pd.DataFrame(
            {
                "order_id": ["O1", "O1-R", "O2"],
                "city": ["Bengaluru", "Bengaluru", "Mumbai"],
                "created_at_ist": pd.to_datetime(
                    ["2026-09-28 01:00:00", "2026-09-28 06:00:00", "2026-09-28 12:00:00"]
                ),
                "status": ["DELIVERED", "REFUNDED", "CANCELLED"],
                "gmv": [500.0, -500.0, 300.0],
                "promised_minutes": [10, 10, 10],
                "delivered_minutes": [9.0, None, None],
            }
        )
        delivered, refunds, cancelled, _ = split_order_statuses(df)
        self.assertEqual(len(delivered), 1)
        self.assertEqual(len(refunds), 1)
        self.assertEqual(len(cancelled), 1)
        self.assertEqual(refunds.loc[0, "parent_order_id"], "O1")
        self.assertTrue(bool(refunds.loc[0, "parent_is_night"]))
        self.assertTrue(bool(delivered.loc[0, "is_on_time"]))


class TestCleaningIntegration(unittest.TestCase):
    """Integration tests against the full Zippto Night Owl dataset and SQL."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.raw = load_raw_data(".")
        cls.cleaned = run_cleaning_pipeline(".", raw_data=cls.raw)

    def test_validation_checks_all_pass(self) -> None:
        checks = validate_cleaning(self.raw, self.cleaned)
        assert_all_valid(checks)

    def test_sql_cleaning_matches_python_counts(self) -> None:
        sql_script = Path("sql/01_clean.sql").read_text(encoding="utf-8")
        conn = sqlite3.connect(":memory:")
        try:
            self.raw.orders.to_sql("raw_orders", conn, index=False)
            conn.executescript(sql_script)

            counts = dict(
                conn.execute(
                    """
                    SELECT 'raw_orders', COUNT(*) FROM raw_orders
                    UNION ALL SELECT 'orders_normalized', COUNT(*) FROM orders_normalized
                    UNION ALL SELECT 'orders_dedup', COUNT(*) FROM orders_dedup
                    UNION ALL SELECT 'orders_non_test', COUNT(*) FROM orders_non_test
                    UNION ALL SELECT 'orders_delivered', COUNT(*) FROM orders_delivered
                    UNION ALL SELECT 'refund_transactions', COUNT(*) FROM refund_transactions
                    UNION ALL SELECT 'orders_cancelled', COUNT(*) FROM orders_cancelled
                    """
                ).fetchall()
            )

            self.assertEqual(counts["raw_orders"], len(self.raw.orders))
            self.assertEqual(counts["orders_normalized"], len(self.cleaned.orders_normalized))
            self.assertEqual(counts["orders_dedup"], len(self.cleaned.orders_dedup))
            self.assertEqual(counts["orders_non_test"], len(self.cleaned.orders_non_test))
            self.assertEqual(counts["orders_delivered"], len(self.cleaned.delivered_orders))
            self.assertEqual(counts["refund_transactions"], len(self.cleaned.refund_transactions))
            self.assertEqual(counts["orders_cancelled"], len(self.cleaned.cancelled_orders))

            # Verify SQL night flag and on-time count match Python delivered_orders
            sql_night, sql_since_launch, sql_on_time = conn.execute(
                "SELECT SUM(is_night), SUM(is_since_launch), SUM(is_on_time) FROM orders_delivered"
            ).fetchone()
            self.assertEqual(sql_night, int(self.cleaned.delivered_orders["is_night"].sum()))
            self.assertEqual(
                sql_since_launch, int(self.cleaned.delivered_orders["is_since_launch"].sum())
            )
            self.assertEqual(sql_on_time, int(self.cleaned.delivered_orders["is_on_time"].sum()))

            # Verify SQL unlinked refunds = 0
            sql_unlinked = conn.execute(
                "SELECT COUNT(*) FROM refund_transactions WHERE parent_created_at_ist IS NULL"
            ).fetchone()[0]
            self.assertEqual(sql_unlinked, 0)
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
