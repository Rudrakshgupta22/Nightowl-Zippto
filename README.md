# Zippto Night Owl — Analytics, Unit Economics & Experiment Readout

**India AI Open Round 2 — Data Analyst (Build)**

## 1. Project Overview & Problem Statement

Zippto launched **Night Owl** (00:00–04:00 IST rapid delivery across 16 night-enabled dark stores in Bengaluru, Mumbai, Gurugram, and Hyderabad) in Week 9 (`2026-09-28` IST), accompanied by a 42,000-user randomised **Free Delivery** experiment (`free_delivery` vs. `control`).

This project answers 12 core business questions, audits and cleans 340,249 raw order records, builds a reconciled unit-economics engine incorporating fixed store-night operating costs (`₹2,300/store-night`, including zero-order nights), delivers a rigorous statistical experiment readout, provides a 1-page CFO decision memo, and ships an interactive 7-page Streamlit Business Intelligence dashboard.

**Live Dashboard:** [https://nightowl-zipto.streamlit.app/](https://nightowl-zipto.streamlit.app/)  
**GitHub Repository:** [https://github.com/Rudrakshgupta22/Nightowl-Zippto](https://github.com/Rudrakshgupta22/Nightowl-Zippto)

---

## 2. Key Analytical Findings

| Metric / Finding | Value | Interpretation |
|---|---:|---|
| **Cleaned Delivered Orders (16 Weeks)** | **316,981** | From 340,249 raw rows (3,702 dupes & 900 distinct test orders removed; 10,005 refunds linked separately) |
| **Night Order Share (Since Launch)** | **16.89%** | 29,343 night orders out of 173,726 delivered since launch |
| **Night vs. Day CM / Order** | **-₹25.62 vs. +₹94.88** | Night Owl loses **₹751,693** net (₹1,345,907 var CM − ₹2,097,600 store-night cost) |
| **Store-Night Break-Even Gap** | **32.17 vs. 50.14** | Actual orders/store-night vs. break-even required; all 4 cities lose money at night |
| **Most Negative City (Night CM/Order)** | **Hyderabad (-₹56.49)** | Gurugram: -₹55.24; Mumbai: -₹13.36; Bengaluru: -₹5.61 |
| **Night Repeat Rate & On-Time %** | **85.72% & 80.31%** | Strong customer stickiness & SLA (vs. 66.58% day on-time) |
| **Free Delivery Frequency Lift** | **+14.85% (`p = 0.0002`)** | 0.7467 vs. 0.6501 night orders/user, but **decayed to -0.03% by Week 8** |
| **Free Delivery Conv / AOV / Margin** | **+0.35 pp / +₹0.99 / -₹12.73** | Conversion (`p=0.377`) & AOV (`p=0.700`) NS; Night variable CM/user fell **-33.13%** |

**CFO Recommendation:** Discontinue unconditional free delivery immediately, pause night hours in Hyderabad and Gurugram (eliminating 76.5% of night losses), and run a controlled MOV-gated pricing experiment in Bengaluru and Mumbai.

---

## 3. Visual Previews

| Weekly Novelty Decay | Experiment Impact & 95% CIs |
|---|---|
| ![Weekly Novelty](report/charts/experiment_weekly_novelty.png) | ![Experiment Lift Summary](report/charts/experiment_lift_summary.png) |

| Baseline Balance (SMDs) | City Night Profitability Bridge |
|---|---|
| ![Baseline Balance](report/charts/experiment_baseline_balance.png) | ![City Night CM](report/charts/experiment_city_night_cm.png) |

---

## 4. Technology Stack & Architecture

- **Data Cleaning & Validation**: Python (`pandas`), SQL (`sqlite3` via `sql/01_clean.sql`), `unittest`
- **Financial & Question Engine**: Python (`src/finance.py`, `src/questions.py`), SQL (`sql/02_margin.sql`, `sql/03_questions.sql`)
- **Statistical Inference**: `scipy.stats`, `numpy` (5,000-rep user-level & cluster-ratio bootstraps), `matplotlib`
- **Interactive Dashboard**: `streamlit`, `plotly`, `duckdb` (in-memory `City → Store → Orders` drill-down)

See [ARCHITECTURE.md](file:///d:/nightowl/ARCHITECTURE.md) for the end-to-end data flow and the SQLite (Phase 1–2 validation) vs. DuckDB (Phase 4 dashboard drill-down) distinction.

---

## 5. Installation & Local Execution

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. (Optional) Re-run cleaning, financial engine, 12-question SQL check, and experiment readout
python -m src.cleaning
python -m src.validation
python -m src.finance
python -m src.questions
python -m analysis.experiment

# 3. Run the complete 26-test verification suite
python -m unittest discover -s tests -v

# 4. Launch the interactive dashboard
streamlit run app.py
```

---

## 6. Reports & Deliverables

- **CFO Memo (1-page PDF & editable source)**: [report/CFO_MEMO.pdf](file:///d:/nightowl/report/CFO_MEMO.pdf) | [report/CFO_MEMO.md](file:///d:/nightowl/report/CFO_MEMO.md)
- **Final Project Summary**: [report/FINAL_PROJECT_SUMMARY.md](file:///d:/nightowl/report/FINAL_PROJECT_SUMMARY.md) | [report/FINAL_PROJECT_SUMMARY.pdf](file:///d:/nightowl/report/FINAL_PROJECT_SUMMARY.pdf)
- **12 Business Questions & Validation**: [report/ANSWERS.md](file:///d:/nightowl/report/ANSWERS.md) | [report/ANSWER_VALIDATION.md](file:///d:/nightowl/report/ANSWER_VALIDATION.md)
- **Unit Economics & Financial Methodology**: [report/UNIT_ECONOMICS.md](file:///d:/nightowl/report/UNIT_ECONOMICS.md) | [report/FINANCIAL_METHODOLOGY.md](file:///d:/nightowl/report/FINANCIAL_METHODOLOGY.md)
- **Experiment Readout & Methodology**: [report/EXPERIMENT_ANALYSIS.md](file:///d:/nightowl/report/EXPERIMENT_ANALYSIS.md) | [report/EXPERIMENT_METHODOLOGY.md](file:///d:/nightowl/report/EXPERIMENT_METHODOLOGY.md) | [report/EXPERIMENT_RESULTS.md](file:///d:/nightowl/report/EXPERIMENT_RESULTS.md)
- **Data Quality & Dictionary**: [report/DATA_QUALITY_REPORT.md](file:///d:/nightowl/report/DATA_QUALITY_REPORT.md) | [report/DATA_DICTIONARY.md](file:///d:/nightowl/report/DATA_DICTIONARY.md)
- **AI Judgment Log**: [report/AI_USAGE_LOG.md](file:///d:/nightowl/report/AI_USAGE_LOG.md)
- **Dashboard Docs & Testing**: [report/DASHBOARD_DOCUMENTATION.md](file:///d:/nightowl/report/DASHBOARD_DOCUMENTATION.md) | [report/DASHBOARD_TESTING.md](file:///d:/nightowl/report/DASHBOARD_TESTING.md)
- **Walkthrough & Decisions**: [WALKTHROUGH_GUIDE.md](file:///d:/nightowl/WALKTHROUGH_GUIDE.md) | [DECISIONS.md](file:///d:/nightowl/DECISIONS.md) | [report/SUBMISSION_CHECKLIST.md](file:///d:/nightowl/report/SUBMISSION_CHECKLIST.md)
