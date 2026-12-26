# Zippto Night Owl — Unit Economics Report (Phase 2)

All figures cover the **since-launch period** (`2026-09-28 00:00:00` IST onwards) on cleaned `DELIVERED` orders (`173,726` total orders: `29,343` Night, `144,383` Day), with `REFUNDED` transactions (`-R`) linked to their parent order's timestamp and city.

---

## 1. Night vs. Day Profitability (Since Launch)

| Segment | Orders | Gross GMV (₹) | Refund GMV (₹) | Net GMV (₹) | Discounts (₹) | Delivery Fees (₹) | Net Revenue (₹) | Rider Cost (₹) | Packaging (₹) | Variable CM (₹) | Var CM / Order (₹) | Store Fixed Cost (₹) | Net CM (₹) | Net CM / Order (₹) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Night (00:00–03:59 IST)** | 29,343 | 13,940,154.26 | -378,998.28 | 13,561,155.98 | 318,078.94 | 339,725.00 | 3,253,201.95 | 1,701,894.00 | 205,401.00 | 1,345,906.95 | 45.87 | 2,097,600.00 | -751,693.05 | **-25.62** |
| **Day (04:00–23:59 IST)** | 144,383 | 83,063,651.18 | -1,503,782.75 | 81,559,868.43 | 1,693,106.82 | 2,165,745.00 | 19,736,432.55 | 5,026,270.00 | 1,010,681.00 | 13,699,481.55 | 94.88 | 0.00 | 13,699,481.55 | **94.88** |
| **Total Since Launch** | **173,726** | **97,003,805.44** | **-1,882,781.03** | **95,121,024.41** | **2,011,185.76** | **2,505,470.00** | **22,989,634.50** | **6,728,164.00** | **1,216,082.00** | **15,045,388.50** | **86.60** | **2,097,600.00** | **12,947,788.50** | **74.53** |

Key takeaway: Every Night order generates **+₹45.87** in variable contribution before fixed store costs (vs. **+₹94.88** during the day, driven by lower night AOV ₹475.08 vs ₹575.30, higher night rider cost ₹58 vs ₹34–42, and lower delivery fees due to the free-delivery test). However, **₹2,097,600.00** in fixed night store operating costs turns Night Owl into a **-₹751,693.05** net loss (**-₹25.62/order**).

---

## 2. Store-Night Cost Reconciliation (912 Store-Nights)

- **Eligible night stores**: 16 (`4` per city in `stores.csv` with `night_enabled = True`). Zero night orders occurred in the 12 non-night-enabled stores.
- **Calendar window**: `2026-09-28` through `2026-11-23` inclusive (**57 calendar days**, matching the dataset's max IST timestamp `2026-11-23 05:03:47`).
- **Total store-nights**: `16 × 57 = 912` store-night records (`912 × ₹2,300 = ₹2,097,600.00`).
  - **896 active store-nights** (`2026-09-28` to `2026-11-22`, 10–66 orders each): `₹2,060,800.00` explicitly allocated to the 29,343 night orders (`₹2,300 / N` per store-night).
  - **16 zero-order store-nights** (all 16 stores on `2026-11-23`, when 36 refund events occurred but 0 new orders were placed): `₹36,800.00` retained in full at store, city, and company aggregate levels.
  - *Dataset-end sensitivity*: On a 56-day delivered-order-only convention (`2026-09-28` to `2026-11-22`, 896 store-nights = `₹2,060,800`), Night CM/order would be `-₹24.36` (a `₹1.25/order` difference).

---

## 3. City-Level Profitability (Since Launch)

### 3.1 Night Profitability by City (Ranked Worst to Best CM / Night Order)

| City | Night Orders | Net GMV (₹) | Variable CM (₹) | Var CM / Order (₹) | Store-Nights (Zero-Order) | Total Store Cost (₹) | Net CM (₹) | Net CM / Order (₹) | Actual Orders / Night | Break-Even Orders / Night |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Hyderabad** | 5,061 | 2,362,027.70 | 238,499.58 | 47.12 | 228 (4) | 524,400.00 | -285,900.42 | **-56.49** | 22.20 | 48.81 |
| **Gurugram** | 5,239 | 2,402,155.15 | 234,978.10 | 44.85 | 228 (4) | 524,400.00 | -289,421.90 | **-55.24** | 22.98 | 51.28 |
| **Mumbai** | 8,973 | 4,124,152.04 | 404,482.13 | 45.08 | 228 (4) | 524,400.00 | -119,917.87 | **-13.36** | 39.36 | 51.02 |
| **Bengaluru** | 10,070 | 4,672,821.09 | 467,947.14 | 46.47 | 228 (4) | 524,400.00 | -56,452.86 | **-5.61** | 44.17 | 49.49 |
| **Total Night** | **29,343** | **13,561,155.98** | **1,345,906.95** | **45.87** | **912 (16)** | **2,097,600.00** | **-751,693.05** | **-25.62** | **32.17** | **50.14** |

- **Most negative per night order**: **Hyderabad** (`-₹56.49/order`). Note: Gurugram has a slightly larger *total* night loss (`-₹289,421.90` vs Hyderabad's `-₹285,900.42`) due to slightly lower variable margin per order (`₹44.85` vs `₹47.12`).
- **Least negative per night order**: **Bengaluru** (`-₹5.61/order`), which is within ~5.3 orders/store-night of break-even.

### 3.2 Overall Profitability by City Since Launch (Night + Day Combined)

| City | Total Orders | Net GMV (₹) | Variable CM (₹) | Night Store Cost (₹) | Net CM (₹) | Net CM / Order (₹) |
|---|---:|---:|---:|---:|---:|---:|
| **Bengaluru** | 58,749 | 32,123,771.74 | 5,076,545.11 | 524,400.00 | 4,552,145.11 | **77.48** |
| **Mumbai** | 53,326 | 29,164,027.49 | 4,610,389.93 | 524,400.00 | 4,085,989.93 | **76.62** |
| **Gurugram** | 31,009 | 17,017,372.66 | 2,692,077.44 | 524,400.00 | 2,167,677.44 | **69.90** |
| **Hyderabad** | 30,642 | 16,815,852.52 | 2,666,376.03 | 524,400.00 | 2,141,976.03 | **69.90** |
| **Company Total** | **173,726** | **95,121,024.41** | **15,045,388.50** | **2,097,600.00** | **12,947,788.50** | **74.53** |

---

## 4. Hour-Band Profitability (Since Launch)

| Hour Band (IST) | Orders | Net GMV (₹) | Net Revenue (₹) | Rider Cost (₹) | Packaging (₹) | Variable CM (₹) | Var CM / Order (₹) | Allocated Store Cost (₹) | Net CM (₹) | Net CM / Order (₹) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `00:00-01:59` | 21,077 | 9,739,668.91 | 2,335,314.24 | 1,222,466.00 | 147,539.00 | 965,309.24 | 45.80 | 1,476,865.35 | -511,556.11 | -24.27 |
| `02:00-03:59` | 8,266 | 3,821,487.07 | 917,887.71 | 479,428.00 | 57,862.00 | 380,597.71 | 46.04 | 583,934.65 | -203,336.94 | -24.60 |
| `04:00-11:59` | 30,545 | 17,189,122.06 | 4,161,621.88 | 1,038,530.00 | 213,815.00 | 2,909,276.88 | 95.25 | 0.00 | 2,909,276.88 | 95.25 |
| `12:00-17:59` | 49,634 | 28,138,691.05 | 6,807,011.49 | 1,687,556.00 | 347,438.00 | 4,772,017.49 | 96.14 | 0.00 | 4,772,017.49 | 96.14 |
| `18:00-23:59` | 64,204 | 36,232,055.32 | 8,767,799.18 | 2,300,184.00 | 449,428.00 | 6,018,187.18 | 93.74 | 0.00 | 6,018,187.18 | 93.74 |
| `Unallocated (Zero-order store-nights)` | 0 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | — | 36,800.00 | -36,800.00 | — |
| **Total Reconciled** | **173,726** | **95,121,024.41** | **22,989,634.50** | **6,728,164.00** | **1,216,082.00** | **15,045,388.50** | **86.60** | **2,097,600.00** | **12,947,788.50** | **74.53** |

---

## 5. Store-Level Night Profitability & Break-Even Analysis (57 Nights)

| Store ID | City | Night Orders | Active / Zero Nights | Var CM / Order (₹) | Store Cost (₹) | Net CM (₹) | Net CM / Order (₹) | Actual Orders / Night | Break-Even Orders / Night |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `SHYD02` | Hyderabad | 1,240 | 56 / 1 | 47.77 | 131,100.00 | -71,862.52 | -57.95 | 21.75 | 48.15 |
| `SHYD00` | Hyderabad | 1,260 | 56 / 1 | 46.34 | 131,100.00 | -72,715.93 | -57.71 | 22.11 | 49.64 |
| `SGUR00` | Gurugram | 1,269 | 56 / 1 | 45.65 | 131,100.00 | -73,172.59 | -57.66 | 22.26 | 50.39 |
| `SHYD01` | Hyderabad | 1,263 | 56 / 1 | 47.28 | 131,100.00 | -71,379.52 | -56.52 | 22.16 | 48.64 |
| `SGUR03` | Gurugram | 1,322 | 56 / 1 | 44.10 | 131,100.00 | -72,796.82 | -55.07 | 23.19 | 52.15 |
| `SGUR01` | Gurugram | 1,340 | 56 / 1 | 43.35 | 131,100.00 | -73,006.95 | -54.48 | 23.51 | 53.05 |
| `SHYD03` | Hyderabad | 1,298 | 56 / 1 | 47.12 | 131,100.00 | -69,942.45 | -53.88 | 22.77 | 48.81 |
| `SGUR02` | Gurugram | 1,308 | 56 / 1 | 46.37 | 131,100.00 | -70,445.54 | -53.86 | 22.95 | 49.60 |
| `SMUM03` | Mumbai | 2,245 | 56 / 1 | 42.85 | 131,100.00 | -34,910.46 | -15.55 | 39.39 | 53.68 |
| `SMUM00` | Mumbai | 2,169 | 56 / 1 | 46.36 | 131,100.00 | -30,550.40 | -14.09 | 38.05 | 49.61 |
| `SMUM01` | Mumbai | 2,248 | 56 / 1 | 44.67 | 131,100.00 | -30,677.20 | -13.65 | 39.44 | 51.49 |
| `SMUM02` | Mumbai | 2,311 | 56 / 1 | 46.44 | 131,100.00 | -23,779.81 | -10.29 | 40.54 | 49.53 |
| `SBEN02` | Bengaluru | 2,494 | 56 / 1 | 46.05 | 131,100.00 | -16,242.37 | -6.51 | 43.75 | 49.94 |
| `SBEN03` | Bengaluru | 2,471 | 56 / 1 | 46.65 | 131,100.00 | -15,821.62 | -6.40 | 43.35 | 49.30 |
| `SBEN00` | Bengaluru | 2,517 | 56 / 1 | 45.99 | 131,100.00 | -15,335.90 | -6.09 | 44.16 | 50.01 |
| `SBEN01` | Bengaluru | 2,588 | 56 / 1 | 47.16 | 131,100.00 | -9,052.97 | -3.50 | 45.40 | 48.77 |

### Break-Even Findings & Impossible Cases
- **Break-even formula**: `₹2,300 / variable_contribution_per_order` when `variable_contribution_per_order > 0`; mathematically impossible (`breakeven_feasible = False`) whenever `variable_contribution_per_order <= 0`.
- **Store/City aggregates**: Every night-enabled store and city has positive variable contribution (`₹42.85` to `₹47.77` per order), yielding store break-even thresholds between **48.15** (`SHYD02`) and **53.68** (`SMUM03`) orders/store-night (**50.14** overall). None of the 16 stores currently reaches break-even volume on average.
- **Zero-order store-nights**: On the 16 zero-order store-nights (`2026-11-23`), `variable_contribution = ₹0`, so break-even is mathematically undefined (`breakeven_feasible = False`).
- **Experiment fee drag**: `free_delivery` night orders earn **₹34.43** variable CM/order (requiring **66.8** orders/store-night to break even) vs. **₹59.13** for `control` night orders (requiring **38.9** orders/store-night).
