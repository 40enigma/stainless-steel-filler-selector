# Data Dictionary — Stainless Steel Filler Selector (MME-429(L) Group 4)

All raw files live in `data/raw/` and are **immutable** (never modified by scripts).  
All clean files live in `data/clean/` and are **generated exclusively by `notebooks/analysis.ipynb`**.  
Missing/unreported chemical elements are stored as blank (`NaN` / empty CSV cells), never as `0`. Substitution (`0.0 wt%` for unreported residual elements, or documented assumed nitrogen per Lippold & Kotecki, 2005) occurs **only in memory** during calculations and is disclosed to the user.

> **Column-name note (Part A6(iii) vs. Group 4 §8):** Per Group 4 §8 exact schema, elemental columns use `c, mn, si, cr, ni, mo, n, nb, cu` (all in **`wt%`**), equivalents use `creq`/`nieq` (in **`wt% eq.`**), ferrite uses `fn_value`/`fn_predicted`/`fn_measured` (in **`FN`**), and dilution uses `dilution_percent` (in **`%`**).

---

## 1. `data/raw/alloys_raw.csv` & `data/clean/alloys.csv`

Standard/typical chemical compositions of base metals and filler wires in weight percent (`wt%`).

| Column | Meaning | Unit | Type | Allowed / Typical Range | Source / Notes |
| --- | --- | --- | --- | --- | --- |
| `alloy_id` | Short unique identifier | — | string | Non-empty unique key | e.g., `SS304`, `ER309L` |
| `name` | Full alloy / UNS designation | — | string | Non-empty text | ASTM / AWS |
| `type` | Alloy role | — | categorical | `base` or `filler` | Project schema |
| `c` | Carbon | `wt%` | float | 0–100 (typical 0.01–0.30) | ASTM A240, ASTM A36, AWS A5.9 |
| `mn` | Manganese | `wt%` | float | 0–100 (typical 0.5–2.5) | ASTM A240, ASTM A36, AWS A5.9 |
| `si` | Silicon | `wt%` | float | 0–100 (typical 0.1–1.0) | ASTM A240, ASTM A36, AWS A5.9 |
| `cr` | Chromium | `wt%` | float / blank | 0–100 (blank for `A36`) | ASTM A240, AWS A5.9 |
| `ni` | Nickel | `wt%` | float / blank | 0–100 (blank for `A36`) | ASTM A240, AWS A5.9 |
| `mo` | Molybdenum | `wt%` | float / blank | 0–100 (blank for `A36`) | ASTM A240, AWS A5.9 |
| `n` | Nitrogen | `wt%` | float / blank | 0–100 (blank when unspecified) | When blank on stainless alloys: `0.04 wt%` (fillers) / `0.05 wt%` (bases) in memory per Lippold & Kotecki (2005); `0.00 wt%` for carbon steel `A36` |
| `nb` | Niobium (Columbium) | `wt%` | float / blank | 0–100 (blank when unreported) | Imputed to `0.00 wt%` in memory |
| `cu` | Copper | `wt%` | float / blank | 0–100 (blank for `A36`) | Imputed to `0.00 wt%` in memory |
| `value_basis` | Basis of values | — | categorical | `typical` | Typical mid-range standard chemistry |
| `source` | Standard / citation | — | string | Non-empty citation | ASTM A240, ASTM A36, AWS A5.9, Lippold & Kotecki (2005) |

---

## 2. `data/raw/wrc1992_lines_raw.csv` & `data/clean/wrc1992_lines.csv`

**Pixel-digitized** coordinate curves extracted from the official free AWS *Welding Journal* archive PDF of **Kotecki & Siewert (1992), Fig. 6 (p. 176-s)** at 300 DPI (`3117 × 2278 px`, bilinear corner-grid calibrated). Covers $Cr_{eq} \in [17.0, 31.0]$ and $Ni_{eq} \in [9.0, 18.0]$ preserving exact printed curve endpoints.

| Column | Meaning | Unit | Type | Values / Range | Source / Notes |
| --- | --- | --- | --- | --- | --- |
| `line_type` | Curve category | — | categorical | `iso_fn` or `boundary` | 30 solid/dash-dot iso-FN lines (`0–100`) & 3 solidification boundaries |
| `fn_value` | FN level or boundary ID | `FN` or — | string | `0, 2, ..., 30, 35, ..., 100` or `A/AF`, `AF/FA`, `FA/F` | Exact digitized curves from Fig. 6 |
| `creq` | WRC-1992 Chromium eq. | `wt%` eq. | float | `17.0 – 31.0` | $Cr + Mo + 0.7\,Nb$ |
| `nieq` | WRC-1992 Nickel eq. | `wt%` eq. | float | `9.0 – 18.0` | $Ni + 35\,C + 20\,N + 0.25\,Cu$ |
| `source` | Source attribution | — | string | Non-empty citation | Digitized from Kotecki & Siewert (1992), *Welding Journal* 71(5): 171s–178s, Fig. 6 |

---

## 3. `data/raw/schaeffler_regions_raw.csv` & `data/clean/schaeffler_regions.csv`

**Pixel-digitized** closed-polygon vertices extracted from the classic Schaeffler (1949) diagram as reproduced in **Kotecki & Siewert (1992), Fig. 1 (p. 172-s)** (`Curve 438055`), tiling $[0, 40] \times [0, 30]$ exactly (area = `1200.0000`, zero gaps, zero interior overlaps).

| Column | Meaning | Unit | Type | Values / Range | Source / Notes |
| --- | --- | --- | --- | --- | --- |
| `region` | Schaeffler phase field | — | categorical | `Austenite (A)`, `Austenite + Ferrite (A+F)`, `Ferrite (F)`, `Martensite (M)`, `Austenite + Martensite (A+M)`, `Martensite + Ferrite (M+F)`, `Austenite + Martensite + Ferrite (A+M+F)` | Exact intersections of digitized straight boundaries |
| `creq` | Schaeffler Chromium eq. | `wt%` eq. | float | `0.0 – 40.0` | $Cr + Mo + 1.5\,Si + 0.5\,Nb$ |
| `nieq` | Schaeffler Nickel eq. | `wt%` eq. | float | `0.0 – 30.0` | $Ni + 30\,C + 0.5\,Mn$ |
| `source` | Source attribution | — | string | Non-empty citation | Digitized from Schaeffler (1949), *Metal Progress* 56(11): 680–680B (via K&S 1992 Fig. 1) |

---

## 4. Published Literature Validation Datasets (`data/raw/`)

### 4a. `data/raw/kotecki1992_table1.csv` (36 real measured duplex welds)
Verbatim transcription of **Table 1** (p. 173-s) in Kotecki & Siewert (1992): `weld_number`, `alloy_type` (`2205` or `255`), `creq_wrc` (`wt% eq.`), `nieq_wrc` (`wt% eq.`), `fn_calculated_paper` (`FN`), `fn_measured` (`FN`), `source`.

### 4b. `data/raw/kotecki1992_table2_3.csv` (5 worked-example welds + 2 base plates)
Verbatim transcription of **Tables 2 & 3** (p. 174-s) in Kotecki & Siewert (1992): `example_id`, `description`, `c, mn, si, cr, ni, mo, n, nb, cu` (`wt%`, blank where unreported), `creq_wrc_paper`, `nieq_wrc_paper`, `fn_paper` (`FN`), `source`.

### 4c. `data/raw/test_cases.csv` (Exact Group 4 §8 schema)
| Column | Meaning | Unit | Type | Notes |
| --- | --- | --- | --- | --- |
| `case_id` | Case identifier | — | string | `TC-01`–`TC-06` |
| `base1`, `base2`, `filler` | Alloy IDs | — | string | Keys in `alloys.csv` |
| `dilution_percent` | Base-metal dilution | `%` | float | `0 – 100` |
| `fn_measured` | Reference Ferrite Number | `FN` | float | Representative AWS/literature range or K&S 1992 Table 3 |
| `source` | Citation / DOI | — | string | Verified references |

---

## 5. `data/clean/results.csv` (Exact Group 4 §8 schema)

Generated exclusively by `notebooks/analysis.ipynb` with columns:
`case_id, creq_s, nieq_s, creq_wrc, nieq_wrc, region, fn_predicted, fn_measured, recommended_filler`.

(Note: per Group 4 §8's exact column specification, `results.csv` omits a `source` column; provenance traces via `case_id` to `data/raw/test_cases.csv`.)

---

## Nitrogen Assumption Policy

When nitrogen (`n`) is unreported/blank on a datasheet or in `alloys.csv`:
- **Stainless steel filler metals (`ER308L`, `ER309L`, `ER316L`, `ER312`):** `0.04 wt%` assumed (per AWS A5.9 solid-wire guidance in Lippold & Kotecki, 2005).
- **Stainless steel base metals (`SS304`, `SS304L`, `SS316L`):** `0.05 wt%` assumed when blank.
- **Carbon steel (`A36`):** `0.00 wt%` assumed in calculation (typical residual N ≈ `0.004 wt%` per Kotecki & Siewert 1992 Table 3, shift in `Ni_eq` ≈ `+0.08`, negligible relative to stainless alloys).
- All other blank elements (`nb`, `mo`, `cr`, `ni`, `cu`) default to `0.00 wt%` **only in memory**.
