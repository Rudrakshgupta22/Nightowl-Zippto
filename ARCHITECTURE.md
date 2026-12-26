# Zippto Night Owl — System Architecture

## 1. End-to-End Pipeline Architecture

```text
Raw Source Files (Unmodified)
  orders.csv (340,249) + customers.csv (42,000) + stores.csv (28)
  riders.csv (240) + experiment_assignment.csv (42,000)
  cost_rider_by_hour.csv (24) + cost_sheet.json
        │
        ▼
Phase 1: Cleaning & Hygiene (src/cleaning.py + sql/01_clean.sql [SQLite])
  1. normalize_timestamps  -> legacy_pos UTC (+05:30) & app naive IST
  2. standardize_cities    -> trim + map 13 variants to 4 canonical cities
  3. deduplicate_orders    -> 3,702 duplicate order_ids removed
  4. exclude_test_orders   -> 900 distinct QA orders removed (is_test=True)
  5. split_order_statuses  -> orders_delivered (316,981), refund_transactions (10,005), orders_cancelled (8,661)
        │
        ▼  data/cleaned/
Phase 2: Unit Economics & 12 Questions (src/finance.py + sql/02_margin.sql + sql/03_questions.sql [SQLite])
  - Order-level net GMV, 22% goods margin + refund reversal + delivery fee - rider - ₹7 pkg
  - Complete 912-row store-night calendar (16 night stores × 57 days, retaining 16 zero-order nights = ₹36,800)
  - User-level experiment base (42,000 assigned users, zero-order users retained)
        │
        ▼
Phase 3: Statistical Experiment Readout (analysis/experiment.py)
  - Randomisation & baseline SMD balance checks
  - Two-proportion z-test (conversion) & 5,000-rep user-level / cluster bootstrap CIs
  - Weekly novelty trend (Weeks 1–8 + partial Nov 23) & HC1 OLS cannibalisation sensitivity
        │
        ▼
Phase 4: Interactive BI Dashboard (app.py)
  - Streamlit + Plotly + @st.cache_data + DuckDB (in-memory City -> Store -> Orders drill-down)
```

---

## 2. SQL Engine Distinction: SQLite vs. DuckDB

- **Phase 1 & Phase 2 Batch Validation (`sqlite3`)**: During Phases 1–2, `duckdb` was not installed in the base Python environment. All batch SQL transformations ([sql/01_clean.sql](file:///d:/nightowl/sql/01_clean.sql), [sql/02_margin.sql](file:///d:/nightowl/sql/02_margin.sql), [sql/03_questions.sql](file:///d:/nightowl/sql/03_questions.sql)) were authored and verified against Python's built-in `sqlite3` engine in [src/questions.py](file:///d:/nightowl/src/questions.py) and `tests/test_cleaning.py` / `tests/test_finance.py`.
- **Phase 4 Interactive Drill-Down (`duckdb`)**: For the Streamlit dashboard ([app.py](file:///d:/nightowl/app.py)), `duckdb` was added to [requirements.txt](file:///d:/nightowl/requirements.txt) and used inside `render_city_intelligence()` to execute fast parameterized `City → Store → Orders` aggregation and row-level drill-down queries over filtered DataFrames in memory.

---

## 3. Repository Directory Structure

```text
nightowl/
├── app.py                          # Streamlit dashboard root entry point
├── requirements.txt                # Deployment dependencies
├── .streamlit/config.toml          # Dark analytics theme & headless config
├── src/
│   ├── data_loader.py              # Raw CSV/JSON loader with explicit dtypes
│   ├── cleaning.py                 # Phase 1 cleaning pipeline & audit log
│   ├── validation.py               # 9 Phase 1 reconciliation assertions
│   ├── finance.py                  # Phase 2 financial & store-night calendar engine
│   └── questions.py                # Python vs SQLite parity runner for 12 questions
├── analysis/
│   └── experiment.py               # Phase 3 statistical readout & chart generator
├── sql/
│   ├── 01_clean.sql                # Phase 1 SQL cleaning script (SQLite)
│   ├── 02_margin.sql               # Phase 2 margin & 912-row store-night calendar (SQLite)
│   └── 03_questions.sql            # All 12 business question queries (SQLite)
├── data/cleaned/                   # Staged analytical CSVs (raw files untouched)
├── tests/                          # 26 unit, integration, SQL-parity, and UI tests
└── report/                         # CFO memo PDF, AI log, charts, and technical docs
```
