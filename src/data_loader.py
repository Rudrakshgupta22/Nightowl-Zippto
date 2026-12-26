"""Data loader for the Zippto Night Owl raw dataset.

Reads all original source files from the workspace without modifying them.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict

import pandas as pd


@dataclass(frozen=True)
class RawDataset:
    """Container for all raw source tables and cost configuration."""

    orders: pd.DataFrame
    customers: pd.DataFrame
    stores: pd.DataFrame
    riders: pd.DataFrame
    experiment_assignment: pd.DataFrame
    cost_rider_by_hour: pd.DataFrame
    cost_sheet: Dict[str, Any]


def load_raw_data(data_dir: str | Path = ".") -> RawDataset:
    """Load all raw source files with explicit dtypes.

    Args:
        data_dir: Directory containing the original dataset files.

    Returns:
        RawDataset containing DataFrames for each CSV and the parsed cost_sheet dict.

    Assumptions:
        - Source CSVs and JSON exist in `data_dir` with their original filenames.
        - String IDs and timestamps are read as strings so cleaning functions
          can parse and validate them explicitly.
    """
    base = Path(data_dir)

    orders = pd.read_csv(
        base / "orders.csv",
        dtype={
            "order_id": "string",
            "customer_id": "string",
            "store_id": "string",
            "rider_id": "string",
            "city": "string",
            "created_at": "string",
            "source_system": "string",
            "status": "string",
            "gmv": "float64",
            "discount": "float64",
            "delivery_fee": "float64",
            "promo_code": "string",
            "promised_minutes": "int64",
            "delivered_minutes": "float64",
            "is_test": "bool",
        },
    )

    customers = pd.read_csv(
        base / "customers.csv",
        dtype={
            "customer_id": "string",
            "city": "string",
            "signup_date": "string",
        },
    )

    stores = pd.read_csv(
        base / "stores.csv",
        dtype={
            "store_id": "string",
            "city": "string",
            "night_enabled": "bool",
        },
    )

    riders = pd.read_csv(
        base / "riders.csv",
        dtype={
            "rider_id": "string",
            "city": "string",
        },
    )

    experiment_assignment = pd.read_csv(
        base / "experiment_assignment.csv",
        dtype={
            "customer_id": "string",
            "experiment_group": "string",
            "assigned_at": "string",
        },
    )

    cost_rider_by_hour = pd.read_csv(
        base / "cost_rider_by_hour.csv",
        dtype={
            "hour": "int64",
            "rider_cost_per_order": "float64",
        },
    )

    with (base / "cost_sheet.json").open("r", encoding="utf-8") as f:
        cost_sheet = json.load(f)

    return RawDataset(
        orders=orders,
        customers=customers,
        stores=stores,
        riders=riders,
        experiment_assignment=experiment_assignment,
        cost_rider_by_hour=cost_rider_by_hour,
        cost_sheet=cost_sheet,
    )
