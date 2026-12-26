"""Validation checks and assertions for Phase 1 cleaned data."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List

import pandas as pd

from src.cleaning import CleanedDataset, run_cleaning_pipeline
from src.data_loader import RawDataset, load_raw_data

CANONICAL_CITIES = {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
PROFILED_RAW_ORDERS = 340_249
PROFILED_DUPLICATES = 3_702
PROFILED_UTC_ROWS = 102_224
PROFILED_IST_ROWS = 238_025
PROFILED_RAW_TEST_ROWS = 917
PROFILED_DISTINCT_TEST_ORDERS = 900
PROFILED_RAW_REFUNDS = 10_128
PROFILED_UNIQUE_REFUNDS = 10_005
PROFILED_DELIVERED_ORDERS = 316_981


@dataclass(frozen=True)
class ValidationCheck:
    """Result of a single validation assertion."""

    name: str
    passed: bool
    expected: str
    actual: str
    details: str


def validate_cleaning(raw: RawDataset, cleaned: CleanedDataset) -> List[ValidationCheck]:
    """Run all Phase 1 data quality and reconciliation checks.

    Args:
        raw: RawDataset loaded from source files.
        cleaned: CleanedDataset produced by `run_cleaning_pipeline`.

    Returns:
        List of ValidationCheck objects.

    Raises:
        AssertionError: If any validation check fails when `assert_all_valid` is called.
    """
    checks: List[ValidationCheck] = []

    # 1. Raw count & timestamp normalization checks
    raw_count = len(raw.orders)
    checks.append(
        ValidationCheck(
            name="raw_order_count",
            passed=raw_count == PROFILED_RAW_ORDERS,
            expected=f"{PROFILED_RAW_ORDERS:,}",
            actual=f"{raw_count:,}",
            details="Raw orders.csv row count matches independent profile.",
        )
    )

    utc_rows = int((raw.orders["source_system"] == "legacy_pos").sum())
    ist_rows = int((raw.orders["source_system"] == "app").sum())
    null_ts = int(cleaned.orders_normalized["created_at_ist"].isna().sum())
    checks.append(
        ValidationCheck(
            name="timestamp_normalization",
            passed=(
                utc_rows == PROFILED_UTC_ROWS
                and ist_rows == PROFILED_IST_ROWS
                and null_ts == 0
            ),
            expected=f"UTC={PROFILED_UTC_ROWS:,}, IST={PROFILED_IST_ROWS:,}, nulls=0",
            actual=f"UTC={utc_rows:,}, IST={ist_rows:,}, nulls={null_ts}",
            details="All legacy_pos UTC timestamps converted to IST; all app IST timestamps parsed.",
        )
    )

    # Verify legacy_pos timestamps actually shifted +05:30 relative to raw UTC string
    pos_sample = cleaned.orders_normalized.loc[
        cleaned.orders_normalized["source_system"] == "legacy_pos"
    ]
    raw_utc_naive = pd.to_datetime(pos_sample["raw_created_at"], utc=True).dt.tz_localize(None)
    offset_ok = bool(((pos_sample["created_at_ist"] - raw_utc_naive) == pd.Timedelta(hours=5, minutes=30)).all())
    checks.append(
        ValidationCheck(
            name="utc_to_ist_offset_exact",
            passed=offset_ok,
            expected="All legacy_pos rows shifted +05:30",
            actual="All shifted +05:30" if offset_ok else "Offset mismatch",
            details="Verifies legacy_pos conversion from UTC to Asia/Kolkata.",
        )
    )

    # 2. City standardization
    norm_cities = set(cleaned.orders_normalized["city"].dropna().unique())
    null_cities = int(cleaned.orders_normalized["city"].isna().sum())
    checks.append(
        ValidationCheck(
            name="city_standardization",
            passed=(norm_cities == CANONICAL_CITIES and null_cities == 0),
            expected=f"{sorted(CANONICAL_CITIES)}, nulls=0",
            actual=f"{sorted(norm_cities)}, nulls={null_cities}",
            details="All raw city variants map cleanly to the 4 canonical cities.",
        )
    )

    # 3. Duplicate reconciliation
    dupes_removed = len(cleaned.orders_normalized) - len(cleaned.orders_dedup)
    dup_pairs = cleaned.orders_normalized[
        cleaned.orders_normalized.duplicated(subset=["order_id"], keep=False)
    ]
    business_cols = [
        "order_id",
        "customer_id",
        "store_id",
        "rider_id",
        "city",
        "created_at_ist",
        "status",
        "gmv",
        "discount",
        "delivery_fee",
        "promo_code",
        "promised_minutes",
        "delivered_minutes",
        "is_test",
    ]
    unique_dup_entities = len(dup_pairs.drop_duplicates(subset=business_cols))
    checks.append(
        ValidationCheck(
            name="duplicate_reconciliation",
            passed=(
                dupes_removed == PROFILED_DUPLICATES
                and unique_dup_entities == PROFILED_DUPLICATES
                and cleaned.orders_dedup["order_id"].is_unique
            ),
            expected=f"removed={PROFILED_DUPLICATES:,}, matching_pairs={PROFILED_DUPLICATES:,}, unique_ids=True",
            actual=(
                f"removed={dupes_removed:,}, matching_pairs={unique_dup_entities:,}, "
                f"unique_ids={cleaned.orders_dedup['order_id'].is_unique}"
            ),
            details="All duplicate order_id pairs match on normalized business columns.",
        )
    )

    # 4. Test order exclusion
    raw_test_rows = int(raw.orders["is_test"].sum())
    distinct_test_excluded = len(cleaned.orders_dedup) - len(cleaned.orders_non_test)
    remaining_test = int(
        cleaned.delivered_orders["is_test"].sum()
        + cleaned.refund_transactions["is_test"].sum()
        + cleaned.cancelled_orders["is_test"].sum()
    )
    test_cust_remaining = int(
        (cleaned.orders_non_test["customer_id"] == "C_TEST_QA").sum()
    )
    checks.append(
        ValidationCheck(
            name="test_order_exclusion",
            passed=(
                raw_test_rows == PROFILED_RAW_TEST_ROWS
                and distinct_test_excluded == PROFILED_DISTINCT_TEST_ORDERS
                and remaining_test == 0
                and test_cust_remaining == 0
            ),
            expected=(
                f"raw_test={PROFILED_RAW_TEST_ROWS}, distinct_excluded={PROFILED_DISTINCT_TEST_ORDERS}, "
                "remaining=0"
            ),
            actual=(
                f"raw_test={raw_test_rows}, distinct_excluded={distinct_test_excluded}, "
                f"remaining={remaining_test} (C_TEST_QA={test_cust_remaining})"
            ),
            details="All QA test records excluded from analytical tables.",
        )
    )

    # 5. Refund linking & sign checks
    raw_refunds = int((raw.orders["status"] == "REFUNDED").sum())
    clean_refunds = len(cleaned.refund_transactions)
    all_end_r = bool(cleaned.refund_transactions["order_id"].str.endswith("-R").all())
    all_linked = bool(
        cleaned.refund_transactions["parent_order_id"]
        .isin(cleaned.delivered_orders["order_id"])
        .all()
    )
    all_neg_gmv = bool((cleaned.refund_transactions["gmv"] < 0).all())
    checks.append(
        ValidationCheck(
            name="refund_linking_and_signs",
            passed=(
                raw_refunds == PROFILED_RAW_REFUNDS
                and clean_refunds == PROFILED_UNIQUE_REFUNDS
                and all_end_r
                and all_linked
                and all_neg_gmv
            ),
            expected=(
                f"raw={PROFILED_RAW_REFUNDS:,}, unique={PROFILED_UNIQUE_REFUNDS:,}, "
                "all_-R=True, all_linked=True, all_neg_gmv=True"
            ),
            actual=(
                f"raw={raw_refunds:,}, unique={clean_refunds:,}, "
                f"all_-R={all_end_r}, all_linked={all_linked}, all_neg_gmv={all_neg_gmv}"
            ),
            details="All deduplicated refund rows link to delivered parent orders and have negative GMV.",
        )
    )

    # 6. Foreign key & city consistency checks on non-test orders
    non_test = cleaned.orders_non_test
    missing_cust = int((~non_test["customer_id"].isin(raw.customers["customer_id"])).sum())
    missing_store = int((~non_test["store_id"].isin(raw.stores["store_id"])).sum())
    missing_rider = int((~non_test["rider_id"].isin(raw.riders["rider_id"])).sum())

    store_city_mismatch = int(
        (
            non_test.merge(raw.stores[["store_id", "city"]], on="store_id", suffixes=("", "_dim"))
            .pipe(lambda d: d["city"] != d["city_dim"])
            .sum()
        )
    )
    checks.append(
        ValidationCheck(
            name="referential_integrity",
            passed=(
                missing_cust == 0
                and missing_store == 0
                and missing_rider == 0
                and store_city_mismatch == 0
            ),
            expected="missing_cust=0, missing_store=0, missing_rider=0, city_mismatch=0",
            actual=(
                f"missing_cust={missing_cust}, missing_store={missing_store}, "
                f"missing_rider={missing_rider}, city_mismatch={store_city_mismatch}"
            ),
            details="All non-test customer, store, and rider IDs resolve with matching cities.",
        )
    )

    # 7. Delivered order count & partition completeness
    delivered_count = len(cleaned.delivered_orders)
    partition_sum = (
        len(cleaned.delivered_orders)
        + len(cleaned.refund_transactions)
        + len(cleaned.cancelled_orders)
    )
    null_delivered_mins = int(cleaned.delivered_orders["delivered_minutes"].isna().sum())
    checks.append(
        ValidationCheck(
            name="delivered_order_count",
            passed=(
                delivered_count == PROFILED_DELIVERED_ORDERS
                and partition_sum == len(cleaned.orders_non_test)
                and null_delivered_mins == 0
            ),
            expected=f"delivered={PROFILED_DELIVERED_ORDERS:,}, partition_complete=True, null_mins=0",
            actual=(
                f"delivered={delivered_count:,}, partition_complete={partition_sum == len(cleaned.orders_non_test)}, "
                f"null_mins={null_delivered_mins}"
            ),
            details="Delivered order count matches independent profile with zero missing delivery times.",
        )
    )

    return checks


def assert_all_valid(checks: List[ValidationCheck]) -> None:
    """Raise AssertionError if any validation check failed."""
    failed = [c for c in checks if not c.passed]
    if failed:
        summary = "\n".join(
            f"  - {c.name}: expected {c.expected}, got {c.actual}" for c in failed
        )
        raise AssertionError(f"Validation failed:\n{summary}")


if __name__ == "__main__":
    raw_ds = load_raw_data(".")
    cleaned_ds = run_cleaning_pipeline(".", raw_data=raw_ds)
    results = validate_cleaning(raw_ds, cleaned_ds)
    for chk in results:
        status = "PASS" if chk.passed else "FAIL"
        print(f"[{status}] {chk.name}: {chk.actual} (expected: {chk.expected})")
    assert_all_valid(results)
    print(f"\nAll {len(results)} validation checks passed.")
