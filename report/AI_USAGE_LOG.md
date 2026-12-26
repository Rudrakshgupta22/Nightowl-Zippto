# Zippto Night Owl — AI Usage & Verification Log (M7)

This log documents genuine AI assistance used across Phases 1–5, what was independently verified, and the real errors, ambiguities, and architecture discrepancies caught and resolved during development.

---

## 1. Dataset Profiling Assistance
- **What AI generated**: Exploratory pandas scripts to profile `orders.csv`, `customers.csv`, `stores.csv`, `riders.csv`, `experiment_assignment.csv`, `cost_rider_by_hour.csv`, and `cost_sheet.json` against `DATASET_PROFILE.md`.
- **What was independently checked**: Reproduced every count directly from raw CSVs: `340,249` raw rows, `3,702` duplicate `order_id` rows, `102,224` UTC (`legacy_pos`) timestamps, `238,025` naive IST (`app`) timestamps, `917` raw / `900` distinct test rows, `10,128` raw / `10,005` unique refunds, and `316,981` delivered orders.
- **What was incorrect, misleading, or uncertain**:
  1. The initial prompt referenced `README(2).md`, which did not exist in the workspace (`README.md` existed).
  2. An initial profiling snippet `delivered.merge(stores[['store_id', 'city']], on='store_id', suffixes=('', '_store'))` compared `city_clean != city`—unintentionally comparing standardized `city_clean` against *raw* `orders.city` (before `stores.city` was suffixed), creating a false `95,247`-row city mismatch alarm.
- **How it was corrected**: Switched to `README.md` after verifying the directory listing, and re-ran the referential check with explicit suffixes (`_store`, `_cust`, `_rider`) against standardized `city_clean`, confirming **0 mismatches** across all `316,981` delivered orders.

## 2. Cleaning Implementation
- **What AI generated**: [src/data_loader.py](file:///d:/nightowl/src/data_loader.py), [src/cleaning.py](file:///d:/nightowl/src/cleaning.py), [src/validation.py](file:///d:/nightowl/src/validation.py), [sql/01_clean.sql](file:///d:/nightowl/sql/01_clean.sql), and [report/DATA_QUALITY_REPORT.md](file:///d:/nightowl/report/DATA_QUALITY_REPORT.md).
- **What was independently checked**: Executed `python -m src.validation` (9 assertions) and `tests/test_cleaning.py`, confirming exact parity between `src/cleaning.py` and `sql/01_clean.sql`.
- **What was incorrect, misleading, or uncertain**: In the Phase 1 audit table inside `report/DATA_QUALITY_REPORT.md`, the `retain_delivered_orders` row recorded `316,981` under `Rows Affected`, making it look like `316,981` rows were removed rather than retained (`18,666` non-delivered rows separated).
- **How it was corrected**: Updated `report/DATA_QUALITY_REPORT.md` in Phase 2 to explicitly state `18,666 excluded` (`10,005 REFUNDED` + `8,661 CANCELLED`) and `316,981 retained`.

## 3. SQL Generation & DuckDB / SQLite Architecture Discrepancy
- **What AI generated**: [sql/01_clean.sql](file:///d:/nightowl/sql/01_clean.sql), [sql/02_margin.sql](file:///d:/nightowl/sql/02_margin.sql), and [sql/03_questions.sql](file:///d:/nightowl/sql/03_questions.sql), plus the Python SQL runner in [src/questions.py](file:///d:/nightowl/src/questions.py).
- **What was independently checked**: Executed all three SQL scripts against full cleaned data in Python's standard-library `sqlite3` engine and asserted exact parity with Python calculations across all 12 business questions (`question_answers.csv`).
- **What was incorrect, misleading, or uncertain (Architecture Discrepancy)**: The initial architecture plan recommended **DuckDB** for SQL analytics, but `duckdb` was not installed in the Phase 1–2 Python environment (`ModuleNotFoundError: No module named 'duckdb'`). Consequently, Phase 1 and Phase 2 SQL scripts (`01_clean.sql`, `02_margin.sql`, `03_questions.sql`) were authored and validated in **SQLite** (`sqlite3`), whereas **DuckDB** (`duckdb==1.5.6`) was installed later in Phase 4 and used inside [app.py](file:///d:/nightowl/app.py) for fast in-memory `City → Store → Orders` drill-down queries.
- **How it was corrected / documented**: Rather than retrofitting Phase 2 SQL silently or misrepresenting SQLite as DuckDB, we documented the SQLite (Phase 1–2 validation) vs. DuckDB (Phase 4 dashboard drill-down) split explicitly across [ARCHITECTURE.md](file:///d:/nightowl/ARCHITECTURE.md), [DECISIONS.md](file:///d:/nightowl/DECISIONS.md), and this log.

## 4. Financial Calculations
- **What AI generated**: [src/finance.py](file:///d:/nightowl/src/finance.py) (`build_order_financials`, `build_store_night_calendar`, `summarize_profitability`, `build_user_experiment_metrics`).
- **What was independently checked**: Validated refund monetary fields (`discount == 0.0`, `delivery_fee == 0.0`, `gmv < 0` for all `10,005` rows), ran manual sample-order arithmetic tests, checked city/store/hour/weighted reconciliations, and independently recomputed Night CM (`-₹751,693.05`), Day CM (`+₹13,699,481.55`), and Bengaluru Net GMV (`₹32,123,771.74`) from raw totals in `test_independent_second_method_verification`.
- **What was incorrect, misleading, or uncertain**: Delivered orders end at `2026-11-22 23:59:33` IST (56 days = 896 store-nights), whereas 36 refund events run through `2026-11-23 05:03:47` IST (57 calendar days = 912 store-nights). Dropping `2026-11-23` would have silently dropped 16 zero-order store-nights (`₹36,800`).
- **How it was corrected**: Implemented the full 57-day inclusive calendar (`912` store-nights = `₹2,097,600.00`), explicitly separated active (`₹2,060,800.00`) vs. zero-order (`₹36,800.00`) fixed costs across all reconciliations, and documented the 56-day sensitivity (`-₹24.36` vs. `-₹25.62/order`) in [report/UNIT_ECONOMICS.md](file:///d:/nightowl/report/UNIT_ECONOMICS.md).

## 5. Statistical Analysis (Phase 3)
- **What AI generated**: [analysis/experiment.py](file:///d:/nightowl/analysis/experiment.py) (chi-square randomisation checks, two-proportion conversion z-test, 5,000-replicate user-level bootstrap for frequency/GMV/margin, cluster-ratio bootstrap for AOV, weekly novelty regression, HC1 OLS cannibalisation sensitivity, and matplotlib charts).
- **What was independently checked**: Verified user denominators (`21,098` vs `20,902`, retaining zero-order users), reconciled `user_experiment_metrics.csv`, inspected all 4 generated PNG charts visually via `read_file`, and ran `tests/test_experiment.py`.
- **What was incorrect, misleading, or uncertain**:
  1. Visual inspection showed `experiment_lift_summary.png` and `experiment_weekly_novelty.png` had percentage labels overlapping error-bar whiskers (`-33.13%` collided with the y-axis label).
  2. `np.where` in `bootstrap_mean_diff` emitted a `RuntimeWarning: divide by zero` on zero-control synthetic unit-test inputs.
  3. Baseline checks revealed small but statistically significant imbalances in `pre_launch_active_rate` (`+1.05 pp`, `p = 0.0017`) and `signup_tenure_days` (`-2.95 days`, `p = 0.0088`) due to `N = 42,000`.
- **How it was corrected**: Adjusted chart label coordinates outside CI bounds and widened axis limits, replaced `np.where` with `np.divide(..., where=boot_c != 0.0)`, and added `analyze_cannibalisation_sensitivity` (HC1 OLS controlling for pre-launch activity/orders) plus explicit reporting of SMDs (`|SMD| <= 0.031`).

## 6. Dashboard Implementation
- **What AI generated**: [app.py](file:///d:/nightowl/app.py), [.streamlit/config.toml](file:///d:/nightowl/.streamlit/config.toml), [requirements.txt](file:///d:/nightowl/requirements.txt), and [report/DASHBOARD_DOCUMENTATION.md](file:///d:/nightowl/report/DASHBOARD_DOCUMENTATION.md).
- **What was independently checked**: Tested all 7 pages and global filters with `streamlit.testing.v1.AppTest` (`tests/test_dashboard.py`) and launched `streamlit run app.py` locally, probing `/_stcore/health` (`200 ok`) and `/` (`200`).
- **What was incorrect, misleading, or uncertain**:
  1. Initial `app.py` used `use_container_width=True`, triggering 25+ Streamlit 1.65 deprecation warnings.
  2. Initial local headless launch blocked on Streamlit's interactive email prompt and threw `PermissionError` accessing `C:\Users\HP\.streamlit\credentials.toml`.
- **How it was corrected**: Replaced all 25 occurrences of `use_container_width=True` with `width="stretch"`, added `gatherUsageStats = false` under `[browser]` in `.streamlit/config.toml`, and verified a clean `200 ok` HTTP startup.

## 7. Debugging and Tests
- **What AI generated**: [tests/test_cleaning.py](file:///d:/nightowl/tests/test_cleaning.py), [tests/test_finance.py](file:///d:/nightowl/tests/test_finance.py), [tests/test_experiment.py](file:///d:/nightowl/tests/test_experiment.py), and [tests/test_dashboard.py](file:///d:/nightowl/tests/test_dashboard.py) (26 tests total).
- **What was independently checked**: Executed `python -m unittest discover -s tests -v` after final edits.
- **What was incorrect, misleading, or uncertain**:
  1. `AppTest.from_file("app.py")` in `tests/test_dashboard.py` initially raised `FileNotFoundError` because Streamlit resolves relative paths from the test file directory (`tests/app.py`).
  2. Early shell commands used bash `&&` chaining in Windows PowerShell 5.1, causing parser errors.
- **How it was corrected**: Resolved `APP_PATH = str(Path(__file__).resolve().parents[1] / "app.py")` in `tests/test_dashboard.py` and used PowerShell `;` with `$LASTEXITCODE` checks.
