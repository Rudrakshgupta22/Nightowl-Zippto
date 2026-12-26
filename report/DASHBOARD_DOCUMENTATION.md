# Zippto Night Owl — Dashboard Documentation (Phase 4)

## 1. Architecture & Entry Point
- **Entry point**: [app.py](file:///d:/nightowl/app.py) at repository root.
- **Configuration**: [.streamlit/config.toml](file:///d:/nightowl/.streamlit/config.toml) (deep navy dark theme `#0B1120`, `#111A2E` card surfaces, `#4F8BF9` restrained blue accent).
- **Dependencies**: [requirements.txt](file:///d:/nightowl/requirements.txt) (`streamlit`, `plotly`, `pandas`, `numpy`, `scipy`, `duckdb`).
- **Portability & Caching**: All file paths use `pathlib.Path(__file__).resolve().parent`. Datasets and financial enrichments are cached via `@st.cache_data` (`load_dashboard_data()`), reusing `src.finance.build_order_financials` and `src.finance.build_store_night_calendar` so KPI definitions match Phase 2 identically. Missing files trigger a clear diagnostic message via `_check_required_files()` before rendering.

---

## 2. Global Sidebar Filters & Calculation Consistency
1. **City**: `Bengaluru`, `Mumbai`, `Gurugram`, `Hyderabad`.
2. **Hour Band (IST)**: `00:00-01:59`, `02:00-03:59`, `04:00-11:59`, `12:00-17:59`, `18:00-23:59`.
3. **Week Preset & Weeks**: Covers `W01`–`W08` (pre-launch), `W09`–`W16` (post-launch), and `Nov 23 (Partial)`.
4. **Experiment Group**: `free_delivery`, `control`.

### Guardrails Implemented
- **Zero-order store-nights (`₹36,800` on `2026-11-23`)**: `apply_filters()` filters `store_night_costs` by `city` and `week_label` whenever any night hour band (`00:00–03:59` IST) is selected, preserving all `912` store-nights (including the `16` zero-order store-nights) without dropping fixed costs.
- **Shared fixed cost under single-arm filters**: When a single experiment arm (`free_delivery` OR `control`) is selected, `_fixed_cost_applicable()` explicitly flags that `₹2,300/store-night` is a shared store-capacity cost and avoids misallocating 100% of store fixed costs to a single arm.
- **Zero-order assigned users in Experiment Lab**: User-level experiment comparisons always retain all assigned customers (`42,000` overall; city-filtered when City filter changes) in the denominator via `LEFT JOIN` against filtered orders.

---

## 3. Dashboard Pages & Metric Definitions

| Page | Purpose | Key Visuals & Controls |
|---|---|---|
| **Executive Overview** | High-level business health | 8 KPI cards with hover tooltips, Weekly Delivered Orders (Night vs Day with W09 launch marker), Daily Net GMV trend, Executive Interpretation |
| **Unit Economics** | P&L bridge & break-even | Interactive Plotly Waterfall (22% Goods Margin, Discounts, Refund Reversal, Delivery Fees, Rider, Packaging, Active & Zero-Order Store-Night Costs), Store Break-Even Gap chart & table |
| **City Intelligence** | City comparison & drill-down | City Net GMV & Night CM/order charts, City summary table, DuckDB-powered **City → Store → Orders** interactive drill-down on actual cleaned records |
| **Time Analysis** | Temporal & SLA diagnostics | Hourly IST demand (0–23), Weekly On-Time Delivery % (Night vs Day), Hour-Band Net CM/order chart & reconciled table (including `Unallocated Zero-Order Store-Nights`) |
| **Experiment Lab** | M4 Free Delivery readout | 5,000-rep bootstrap & z-test summary table distinguishing Significant vs Inconclusive metrics, Weekly Novelty Decay (Weeks 1–8 + `Nov 23 partial`), Baseline Balance SMD plot |
| **Customer Behaviour** | Retention & cross-shopping | Night repeat rate (`85.72%`), Single vs Repeat Night vs Day-Only customer mix, Daytime orders per night customer, Order-frequency histogram |
| **Data Quality** | Audit & validation lineage | 6 hygiene KPI cards (`340,249` raw → `316,981` delivered), Stage-by-stage `cleaning_audit.csv`, 12-question `question_answers.csv` table |

---

## 4. Streamlit Community Cloud Deployment Checklist
- Root entry point: `app.py` (launches via `streamlit run app.py`).
- No hardcoded Windows paths (`Path(__file__).resolve().parent` throughout).
- No secrets, tokens, or credentials committed.
- Required runtime data files (`data/cleaned/*.csv`, `stores.csv`, `customers.csv`, `experiment_assignment.csv`, `cost_rider_by_hour.csv`, `cost_sheet.json`) are self-contained in the repository (largest file `data/cleaned/orders_delivered.csv` is ~57 MB, within GitHub's 100 MB limit).
