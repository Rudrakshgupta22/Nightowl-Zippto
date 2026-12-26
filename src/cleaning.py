"""Reproducible data cleaning pipeline for Zippto Night Owl (Phase 1).

Each cleaning step is a small, single-purpose function that returns the
transformed DataFrame and an audit record of before/after counts.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from src.data_loader import RawDataset, load_raw_data

LAUNCH_CUTOFF_IST = pd.Timestamp("2026-09-28 00:00:00")

CITY_CANONICAL_MAP: Dict[str, str] = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}


@dataclass(frozen=True)
class AuditStep:
    """Row-count audit record for a single cleaning operation."""

    step: str
    rows_before: int
    rows_after: int
    rows_affected: int
    details: str


@dataclass(frozen=True)
class CleanedDataset:
    """Outputs of the Phase 1 cleaning pipeline."""

    orders_normalized: pd.DataFrame
    orders_dedup: pd.DataFrame
    orders_non_test: pd.DataFrame
    delivered_orders: pd.DataFrame
    refund_transactions: pd.DataFrame
    cancelled_orders: pd.DataFrame
    audit_log: List[AuditStep]


def normalize_timestamps(orders: pd.DataFrame) -> Tuple[pd.DataFrame, AuditStep]:
    """Normalize `created_at` timestamps into naive IST (`Asia/Kolkata`).

    Inputs:
        orders: DataFrame with `created_at` (string) and `source_system`.

    Outputs:
        Tuple of (DataFrame with `created_at_ist` datetime64[ns] and `raw_created_at`,
        AuditStep).

    Purpose:
        `legacy_pos` records are stamped in UTC (trailing `Z`), whereas `app`
        records are naive IST. Normalizing to IST before any date/hour/launch
        calculation prevents a 5.5-hour boundary error.

    Assumptions:
        - `source_system == 'legacy_pos'` timestamps are UTC.
        - `source_system == 'app'` timestamps are already IST.
        - Any unexpected `source_system` or unparseable timestamp raises ValueError.
    """
    df = orders.copy()
    df["raw_created_at"] = df["created_at"]

    unknown_sources = set(df["source_system"].dropna().unique()) - {"legacy_pos", "app"}
    if unknown_sources:
        raise ValueError(f"Unexpected source_system values: {sorted(unknown_sources)}")

    is_utc = df["source_system"] == "legacy_pos"
    is_ist = df["source_system"] == "app"

    utc_series = pd.to_datetime(df.loc[is_utc, "created_at"], utc=True, errors="raise")
    ist_from_utc = utc_series.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    ist_native = pd.to_datetime(df.loc[is_ist, "created_at"], errors="raise")

    df["created_at_ist"] = pd.NaT
    df.loc[is_utc, "created_at_ist"] = ist_from_utc
    df.loc[is_ist, "created_at_ist"] = ist_native

    if df["created_at_ist"].isna().any():
        raise ValueError("Null timestamps remain after timezone normalization.")

    utc_count = int(is_utc.sum())
    ist_count = int(is_ist.sum())
    audit = AuditStep(
        step="normalize_timestamps",
        rows_before=len(orders),
        rows_after=len(df),
        rows_affected=utc_count,
        details=f"Converted {utc_count:,} legacy_pos UTC rows to IST; kept {ist_count:,} app IST rows.",
    )
    return df, audit


def standardize_cities(orders: pd.DataFrame) -> Tuple[pd.DataFrame, AuditStep]:
    """Trim whitespace and map all city variants to canonical city names.

    Inputs:
        orders: DataFrame with raw `city` column.

    Outputs:
        Tuple of (DataFrame with `raw_city` and standardized `city`, AuditStep).

    Purpose:
        Unifies casing, trailing spaces, and aliases (e.g., `BLR`, `Bangalore`,
        `Bombay`, `Gurgaon`, `Hyd`) into the four canonical cities.

    Assumptions:
        - Every non-null city string maps via `CITY_CANONICAL_MAP` after `.strip().lower()`.
        - Raises ValueError if any unmapped city value is encountered.
    """
    df = orders.copy()
    df["raw_city"] = df["city"]
    cleaned = df["city"].astype("string").str.strip().str.lower().map(CITY_CANONICAL_MAP)

    unmapped_mask = cleaned.isna()
    if unmapped_mask.any():
        bad_vals = sorted(df.loc[unmapped_mask, "raw_city"].dropna().unique().tolist())
        raise ValueError(f"Unmapped city values encountered: {bad_vals}")

    changed_count = int((df["raw_city"].astype("string") != cleaned).sum())
    df["city"] = cleaned.astype("string")

    audit = AuditStep(
        step="standardize_cities",
        rows_before=len(orders),
        rows_after=len(df),
        rows_affected=changed_count,
        details=f"Standardized {changed_count:,} rows with non-canonical city spellings or whitespace.",
    )
    return df, audit


def deduplicate_orders(orders: pd.DataFrame) -> Tuple[pd.DataFrame, AuditStep]:
    """Deduplicate transaction rows using `order_id` (`keep='first'`).

    Inputs:
        orders: Timestamp-normalized and city-standardized orders DataFrame.

    Outputs:
        Tuple of (deduplicated DataFrame, AuditStep).

    Purpose:
        Removes duplicate `order_id` rows (including cross-source duplicates where
        raw timestamp/city differed before normalization). Refund rows ending in
        `-R` have distinct `order_id`s from their parent order and are preserved.

    Assumptions:
        - Duplicate `order_id` rows represent the same underlying transaction once
          `created_at_ist` and `city` are normalized.
    """
    rows_before = len(orders)
    dedup = orders.drop_duplicates(subset=["order_id"], keep="first").copy()
    rows_after = len(dedup)
    removed = rows_before - rows_after

    before_status = orders["status"].value_counts()
    after_status = dedup["status"].value_counts()
    removed_by_status = (before_status - after_status).fillna(0).astype(int).to_dict()

    audit = AuditStep(
        step="deduplicate_orders",
        rows_before=rows_before,
        rows_after=rows_after,
        rows_affected=removed,
        details=f"Removed {removed:,} duplicate order_id rows; by status: {removed_by_status}.",
    )
    return dedup, audit


def exclude_test_orders(orders: pd.DataFrame) -> Tuple[pd.DataFrame, AuditStep]:
    """Exclude QA/test orders where `is_test` is True.

    Inputs:
        orders: Deduplicated orders DataFrame.

    Outputs:
        Tuple of (non-test orders DataFrame, AuditStep).

    Purpose:
        Removes internal QA test orders (`is_test == True`, e.g., `C_TEST_QA`)
        from analytical tables.

    Assumptions:
        - `is_test` is a reliable boolean flag for test transactions.
    """
    rows_before = len(orders)
    test_mask = orders["is_test"].fillna(False).astype(bool)
    non_test = orders.loc[~test_mask].copy()
    rows_after = len(non_test)
    removed = rows_before - rows_after

    test_by_status = orders.loc[test_mask, "status"].value_counts().to_dict()
    audit = AuditStep(
        step="exclude_test_orders",
        rows_before=rows_before,
        rows_after=rows_after,
        rows_affected=removed,
        details=f"Excluded {removed:,} distinct test orders; by status: {test_by_status}.",
    )
    return non_test, audit


def _add_time_flags(df: pd.DataFrame, ts_col: str = "created_at_ist") -> pd.DataFrame:
    """Derive IST date, hour, night flag (00:00-03:59 IST), and launch flag."""
    out = df.copy()
    out["order_date_ist"] = out[ts_col].dt.date
    out["order_hour_ist"] = out[ts_col].dt.hour
    out["is_night"] = out["order_hour_ist"].between(0, 3)
    out["is_since_launch"] = out[ts_col] >= LAUNCH_CUTOFF_IST
    return out


def split_order_statuses(
    orders_non_test: pd.DataFrame,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, List[AuditStep]]:
    """Split non-test orders into delivered, refund, and cancelled tables.

    Inputs:
        orders_non_test: Deduplicated, non-test orders DataFrame.

    Outputs:
        (delivered_orders, refund_transactions, cancelled_orders, list of AuditSteps)

    Purpose:
        - Retains `DELIVERED` orders for business analysis (order counts, AOV,
          on-time %, unit economics) with derived IST time flags and `is_on_time`.
        - Preserves `REFUNDED` rows as a separate negative transaction table,
          linking each `-R` refund ID to its `parent_order_id` and attributing
          the refund to the parent order's `city` and `created_at_ist` for
          night/day and since-launch analysis.
        - Preserves `CANCELLED` rows separately for audit completeness.

    Assumptions:
        - Every refund `order_id` ends with `-R` and links to a delivered order.
    """
    audits: List[AuditStep] = []
    total_rows = len(orders_non_test)

    delivered = orders_non_test.loc[orders_non_test["status"] == "DELIVERED"].copy()
    delivered = _add_time_flags(delivered, ts_col="created_at_ist")
    delivered["is_on_time"] = delivered["delivered_minutes"] <= delivered["promised_minutes"]

    audits.append(
        AuditStep(
            step="retain_delivered_orders",
            rows_before=total_rows,
            rows_after=len(delivered),
            rows_affected=len(delivered),
            details=f"Retained {len(delivered):,} DELIVERED orders for analytical tables.",
        )
    )

    refunds = orders_non_test.loc[orders_non_test["status"] == "REFUNDED"].copy()
    if not refunds["order_id"].str.endswith("-R").all():
        raise ValueError("Found REFUNDED order_id without '-R' suffix.")

    refunds["parent_order_id"] = refunds["order_id"].str.slice(0, -2)
    refunds = refunds.rename(columns={"created_at_ist": "refund_created_at_ist"})

    parent_lookup = delivered[
        ["order_id", "city", "created_at_ist", "order_date_ist", "order_hour_ist", "is_night", "is_since_launch"]
    ].rename(
        columns={
            "order_id": "parent_order_id",
            "city": "parent_city",
            "created_at_ist": "parent_created_at_ist",
            "order_date_ist": "parent_order_date_ist",
            "order_hour_ist": "parent_order_hour_ist",
            "is_night": "parent_is_night",
            "is_since_launch": "parent_is_since_launch",
        }
    )

    refunds = refunds.merge(parent_lookup, on="parent_order_id", how="left", validate="many_to_one")
    unlinked = int(refunds["parent_created_at_ist"].isna().sum())
    if unlinked > 0:
        raise ValueError(f"{unlinked} refund rows could not link to a delivered parent order.")

    audits.append(
        AuditStep(
            step="extract_refund_transactions",
            rows_before=total_rows,
            rows_after=len(refunds),
            rows_affected=len(refunds),
            details=f"Extracted {len(refunds):,} REFUNDED rows; 100% linked to delivered parent orders.",
        )
    )

    cancelled = orders_non_test.loc[orders_non_test["status"] == "CANCELLED"].copy()
    cancelled = _add_time_flags(cancelled, ts_col="created_at_ist")
    audits.append(
        AuditStep(
            step="extract_cancelled_orders",
            rows_before=total_rows,
            rows_after=len(cancelled),
            rows_affected=len(cancelled),
            details=f"Separated {len(cancelled):,} CANCELLED rows from delivered analysis.",
        )
    )

    return delivered, refunds, cancelled, audits


def run_cleaning_pipeline(
    data_dir: str | Path = ".",
    output_dir: Optional[str | Path] = None,
    raw_data: Optional[RawDataset] = None,
) -> CleanedDataset:
    """Execute the full Phase 1 cleaning pipeline and optionally persist outputs.

    Args:
        data_dir: Directory containing raw source files.
        output_dir: Optional directory where cleaned CSVs and audit log are written.
            Raw source files are never modified.
        raw_data: Optional pre-loaded RawDataset (avoids re-reading CSVs in tests).

    Returns:
        CleanedDataset containing all staged tables and the step-by-step audit_log.
    """
    raw = raw_data if raw_data is not None else load_raw_data(data_dir)
    audit_log: List[AuditStep] = []

    orders_norm, step_ts = normalize_timestamps(raw.orders)
    audit_log.append(step_ts)

    orders_norm, step_city = standardize_cities(orders_norm)
    audit_log.append(step_city)

    orders_dedup, step_dedup = deduplicate_orders(orders_norm)
    audit_log.append(step_dedup)

    orders_non_test, step_test = exclude_test_orders(orders_dedup)
    audit_log.append(step_test)

    delivered, refunds, cancelled, split_audits = split_order_statuses(orders_non_test)
    audit_log.extend(split_audits)

    if output_dir is not None:
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        delivered.to_csv(out_path / "orders_delivered.csv", index=False)
        refunds.to_csv(out_path / "refund_transactions.csv", index=False)
        cancelled.to_csv(out_path / "orders_cancelled.csv", index=False)
        pd.DataFrame([a.__dict__ for a in audit_log]).to_csv(
            out_path / "cleaning_audit.csv", index=False
        )

    return CleanedDataset(
        orders_normalized=orders_norm,
        orders_dedup=orders_dedup,
        orders_non_test=orders_non_test,
        delivered_orders=delivered,
        refund_transactions=refunds,
        cancelled_orders=cancelled,
        audit_log=audit_log,
    )


if __name__ == "__main__":
    result = run_cleaning_pipeline(data_dir=".", output_dir="data/cleaned")
    print("Cleaning Pipeline Audit:")
    for step in result.audit_log:
        print(
            f"  - {step.step}: {step.rows_before:,} -> {step.rows_after:,} "
            f"(affected={step.rows_affected:,}) | {step.details}"
        )
