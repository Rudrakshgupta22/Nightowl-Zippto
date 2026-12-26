# Zippto Night Owl — Dashboard Testing Guide (Phase 4)

## 1. Automated Dashboard Test Suite

Run the Streamlit `AppTest` and filter-invariant suite:

```bash
python -m unittest tests/test_dashboard.py -v
```

Run the entire project test suite (Phases 1–4):

```bash
python -m unittest discover -s tests -v
```

### What `tests/test_dashboard.py` Verifies
1. **File Presence Check**: `_check_required_files()` returns an empty list (`0` missing files).
2. **Filter & Zero-Order Invariants**:
   - Unfiltered scope returns `316,981` delivered orders, `912` store-nights (`16` zero-order store-nights), and `42,000` assigned experiment users.
   - Single-city filter (`Bengaluru`, since launch) returns `228` store-nights (`4` zero-order store-nights) and `14,374` assigned users without dropping zero-order records.
3. **All 7 Pages Render Cleanly**: Iterates `Executive Overview`, `Unit Economics`, `City Intelligence`, `Time Analysis`, `Experiment Lab`, `Customer Behaviour`, and `Data Quality` via `streamlit.testing.v1.AppTest`, verifying zero exceptions.
4. **Interactive Filter Stress Tests**: Applies City (`Bengaluru`) and Day-only Hour Band (`12:00-17:59`, `18:00-23:59`) filters across `Experiment Lab`, `City Intelligence`, and `Unit Economics`, verifying zero exceptions and clean empty/edge-state handling.

---

## 2. Manual Local Verification Procedure

1. Launch locally from repository root:
   ```bash
   streamlit run app.py
   ```
2. Verify HTTP health endpoint (`http://localhost:8501/_stcore/health`) returns `ok` (`200`).
3. Spot-check KPI parity against [report/ANSWERS.md](file:///d:/nightowl/report/ANSWERS.md):
   - Default filters → `Executive Overview` shows `316,981` Delivered Orders, `16.89%` Night Share, `-₹25.62` Night CM/Order, `₹94.88` Day CM/Order, `85.72%` Night Repeat Rate.
   - `Unit Economics` (`Night Only`) shows `₹36,800` Zero-Order Store-Night Cost across `16` nights and `-₹751,693` Net Contribution.
   - `City Intelligence` → Select `Hyderabad` → inspect `SHYD02` (`1,240` night orders) → confirm real order rows display with `order_id`, `gmv`, `rider_cost`, `variable_cm`.
   - `Experiment Lab` → confirm `Night Conversion` (`p = 0.3773`) and `Night AOV` (`p = 0.7003`) are marked **Inconclusive (NS)** while `Night Orders / Assigned User` (`+14.85%`, `p = 0.0002`) and `Night Variable CM / Assigned User` (`-33.13%`, `p = 0.0002`) are marked **Statistically Significant**.
