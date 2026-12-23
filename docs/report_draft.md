# Stainless Steel Filler Selector Using Schaeffler (1949) and WRC-1992 Constitution Diagrams

**Course:** MME-429(L) Materials Engineering Lab-VI — Open-Ended Lab (Experiment 12)  
**Submitted to:** Dr. Muhammad Tauseef Tanvir / Dr. Zafar Iqbal  
**Lab Instructors:** Adnan Mahmood & Asadullah Haider  
**Group:** Group 4  
**Team Members (Group 4 §2 Roles):**  
- **Student A** (Composition database and equivalents): Wajhi Ullah Nisar (`12-3-1-044-2022`)  
- **Student B** (Digitizing the diagrams, region and FN lookup): Muhammad Ahmad (`12-3-1-010-2023`)  
- **Student C** (Streamlit app): Muhammad Talha Sadiq (`12-3-1-012-2023`)  
- **Student D** (Website, report, user manual, README): Munim Khan (`12-3-1-013-2023`)  
- **Student E** (Verification, independent manual testing, and QA): Waleed Bin Waqar (`12-3-1-024-2023`)  
**Date:** December 2026  
**Project Links:** [Website](https://40enigma.github.io/stainless-steel-filler-selector/) | [Streamlit App](https://stainless-steel-filler-selector.streamlit.app/) | [GitHub](https://github.com/40enigma/stainless-steel-filler-selector)

---

## Abstract

Selecting a welding filler metal for austenitic and dissimilar stainless steel joints requires balancing weld-metal phase fractions against competing failure mechanisms: solidification (hot) cracking at low delta-ferrite, brittle martensite and hydrogen-assisted cold cracking under excessive dilution, and toughness loss or sigma-phase embrittlement at high ferrite. This project implements a reproducible Python analysis pipeline and an interactive Streamlit web application combining the **Schaeffler (1949)** and **WRC-1992 (Kotecki & Siewert, 1992)** constitution diagrams, **pixel-digitized directly from the official AWS *Welding Journal* archive PDF** (`Fig. 6` and `Fig. 1 Curve 438055`). Using typical standard chemical compositions (ASTM A240, ASTM A36, AWS A5.9) with documented nitrogen assumptions when omitted on datasheets, the tool computes diluted weld-metal chemistries, classifies Schaeffler phase fields via exact point-in-polygon lookup, interpolates WRC-1992 Ferrite Number (FN) across 0–100 FN (`Cr_eq 17–31`, `Ni_eq 9–18`), sweeps dilution from 0% to 100% to map safe dilution windows, compares four standard fillers (`ER308L`, `ER309L`, `ER316L`, `ER312`), evaluates four metallurgical risks explicitly in words, and exports print-ready Filler Selection Sheets. Independent validation against Kotecki & Siewert (1992) Tables 2–3 yields **MAE = 0.12 FN** (max error **0.19 FN**), and Table 1's 36 real measured duplex welds show digitization **MAE = 0.32 FN** (`31/36` in-bounds, `5` properly flagged out-of-bounds) with experimental scatter **SEE = 8.52 FN** (matching the paper's full-database `Std Err of Y Est = 7.94 FN`). Across six literature-anchored benchmark cases (`TC-01`–`TC-06`), MAE = **0.73 FN**, RMSE = **1.01 FN**, and max error = **2.27 FN**. For a dissimilar SS304-to-A36 carbon-steel joint at 30% dilution, the tool correctly recommends `ER309L` (`Austenite + Ferrite (A+F)`, **6.6 FN**, Mode `FA`, safe dilution window **16.0%–39.5%**), whereas `ER308L` exits WRC-1992 bounds at 30% dilution and enters brittle martensite (`A+M+F` from **22.5%**, `A+M` at **45%–50%**).

---

## 1. Introduction

### 1.1 Stainless Steels and Industrial Significance
Austenitic stainless steels such as AISI 304, 304L, and 316L (ASTM A240) combine excellent corrosion resistance, toughness, and weldability across chemical processing tanks, piping, heat exchangers, and food/pharmaceutical equipment. Adding molybdenum (2.0–3.0 wt% in 316L) suppresses chloride-induced pitting and crevice corrosion, while low-carbon "L" grades (<= 0.030 wt% C) limit chromium-carbide sensitization in the heat-affected zone. In industrial structures, austenitic stainless steel components are frequently joined to low-carbon structural steels such as ASTM A36 (e.g., stainless pipe welded to carbon-steel flanges).

### 1.2 Welding Metallurgy Problems
During fusion welding, the weld pool mixes melted base metals with deposited filler metal according to the base-metal dilution fraction $D$. Improper chemistry balance creates four primary hazards:
1. **Solidification (hot) cracking:** Welds solidifying as primary austenite (Modes `A` and `AF`) segregate sulfur and phosphorus into low-melting liquid films along grain boundaries. Retaining a small controlled amount of delta-ferrite (**>= 3 FN**, Mode `FA`) suppresses cracking.
2. **Martensite formation and brittle welds:** In stainless-to-carbon-steel joints, excessive iron and carbon dilution from the carbon steel depresses $Cr_{eq}$ and shifts the weld into martensite-containing fields (`M`, `A+M`, `M+F`, `A+M+F`), producing high hardness and hydrogen-induced cold cracking.
3. **Excess ferrite and toughness loss:** Over-ferritic weld deposits (`FN > 12–15` in austenitic service) suffer reduced low-temperature impact toughness and impaired corrosion resistance.
4. **Sigma-phase embrittlement:** Prolonged exposure of high-Cr, high-Mo, high-ferrite welds (such as `ER312`) to 550–900 °C during elevated-temperature service or post-weld heat treatment transforms delta-ferrite into brittle intermetallic sigma phase.

### 1.3 Constitution Diagrams
Empirically derived constitution diagrams reduce multi-element compositions (`wt%`) into two axes—chromium equivalent ($Cr_{eq}$, ferrite stabilizers) and nickel equivalent ($Ni_{eq}$, austenite stabilizers). The **Schaeffler (1949)** diagram [1] covers $Cr_{eq} \in [0, 40]$ and $Ni_{eq} \in [0, 30]$, uniquely mapping martensitic phase regions essential for dissimilar welding. The **DeLong (1974)** diagram [4] introduced nitrogen ($N$) and standardized magnetic Ferrite Number (FN) up to ~18 FN. Building on the WRC-1988 database [10], **Kotecki & Siewert (1992)** published the **WRC-1992** diagram [2], adding copper ($Cu$), omitting manganese ($Mn$), extending predictions to **0–100 FN**, and plotting solidification mode boundaries (`A`, `AF`, `FA`, `F`).

### 1.4 Project Aim
The aim of this open-ended lab project is to build a transparent, reproducible, scientifically rigorous **Stainless Steel Filler Selector** web application and analysis pipeline that pairs both Schaeffler (1949) and WRC-1992 diagrams, validates predictions directly against published Kotecki & Siewert (1992) experimental tables and benchmark cases, evaluates dilution sensitivity, enforces strict input validation and accessibility standards, and recommends the safest filler metal with written engineering justification.

---

## 2. Method

### 2.1 Repository Architecture, Digitization, and Data Hygiene
All raw standard/datasheet tables reside immutably in `data/raw/`:
- `alloys_raw.csv`: Four base metals (`SS304`, `SS304L`, `SS316L` from ASTM A240 [6]; `A36` from ASTM A36 [7]) and four AWS A5.9 [5] fillers (`ER308L`, `ER309L`, `ER316L`, `ER312`), stored as typical compositions with **unreported elements left blank** (never written as `0`).
- `wrc1992_lines_raw.csv`: **Pixel-digitized** from the official free AWS *Welding Journal* archive PDF of **Kotecki & Siewert (1992), Fig. 6 (p. 176-s)** rendered at 300 DPI (`3117 × 2278 px`, bilinear corner-grid calibrated). Preserves exact printed endpoints across $Cr_{eq} \in [17.0, 31.0]$, $Ni_{eq} \in [9.0, 18.0]$ for 30 iso-FN lines (`0–100 FN`, rotating slope `dCr/dNi` from `0.825` at `2 FN` to `2.090` at `100 FN`) and three dash-dot solidification boundaries (`A/AF = 0 FN`, `AF/FA`, `FA/F`).
- `schaeffler_regions_raw.csv`: **Pixel-digitized** from **Kotecki & Siewert (1992), Fig. 1 (p. 172-s, Curve 438055)** — ordered polygon vertices tiling $[0, 40] \times [0, 30]$ exactly (area = `1200.0000`, zero gaps, zero interior overlaps).
- `kotecki1992_table1.csv`: Verbatim transcription of **36 real measured duplex stainless steel welds** (Alloys `2205` and `255`) from K&S (1992) Table 1 (p. 173-s).
- `kotecki1992_table2_3.csv`: Verbatim transcription of **5 worked weld/base-plate examples + 2 carbon-steel base plates** from K&S (1992) Tables 2 & 3 (p. 174-s).
- `test_cases.csv`: Six literature-anchored benchmark practice cases (`TC-01`–`TC-06`) citing verified DOIs/references.

No copyrighted raster scans are stored in the repository; all displayed figures are programmatically redrawn from CSV coordinates with `"Adapted from ..."` attribution. The reproducible notebook `notebooks/analysis.ipynb` is the **sole generator** of `data/clean/*`, executes three mandatory metallurgical self-checks, validates K&S (1992) Tables 1–3 and `TC-01`–`TC-06`, writes `data/clean/results.csv`, and exports five figures into `site/images/`.

### 2.2 Governing Equations
All elemental inputs are in weight percent (`wt%`). Unreported optional elements are substituted **only in memory** (`N = 0.04 wt%` for unspecified AWS A5.9 stainless fillers and `0.05 wt%` for unspecified stainless base metals per Lippold & Kotecki [3], `0.00 wt%` for carbon steel `A36`, and `0.00 wt%` for unreported residual `Nb`/`Mo`/`Cu`/`Cr`/`Ni`).

- **Weld dilution mix** ($D \in [0, 1]$):
  $$\mathrm{Weld}_i = D \cdot \frac{\mathrm{Base1}_i + \mathrm{Base2}_i}{2} + (1 - D) \cdot \mathrm{Filler}_i$$
- **Schaeffler (1949) equivalents** [1]:
  $$Cr_{eq} = Cr + Mo + 1.5\,Si + 0.5\,Nb, \qquad Ni_{eq} = Ni + 30\,C + 0.5\,Mn$$
- **WRC-1992 equivalents** [2]:
  $$Cr_{eq} = Cr + Mo + 0.7\,Nb, \qquad Ni_{eq} = Ni + 35\,C + 20\,N + 0.25\,Cu$$

### 2.3 Classification, Interpolation, and Recommendation Algorithm
- **Schaeffler region lookup:** `matplotlib.path.Path.contains_point` tests the weld point against the seven closed polygons from `data/clean/schaeffler_regions.csv`.
- **WRC-1992 FN interpolation & solidification mode:** `scipy.interpolate.LinearNDInterpolator` interpolates strictly within the finite convex hull of the digitized Fig. 6 iso-FN contours. Solidification modes (`A`, `AF`, `FA`, `F`) are determined by interpolating directly against the digitized `A/AF`, `AF/FA`, and `FA/F` boundary curves. Points outside `[17, 31] × [9, 18]` or outside the drawn Fig. 6 envelope return an explicit out-of-bounds warning (no unreliable extrapolation).
- **Thresholds & risk rules:** Default safe window is **3.0–12.0 FN** (configurable in the sidebar per Lippold & Kotecki [3]). All four hazards—hot cracking, martensite formation, excess ferrite, and sigma-phase embrittlement—are reported explicitly in text (`SAFE`, `CAUTION`, `DANGER`), never colour alone.
- **Automated filler ranking:** Ranks `ER308L`, `ER309L`, `ER316L`, and `ER312` by eliminating martensite and out-of-bounds candidates, preferring in-band FN, matching Mo (`>= 1.5 wt%`) when a base metal contains Mo (e.g., `SS316L`), preferring Mode `FA`, avoiding unnecessary Cr/Mo over-alloying on matching 304/304L joints (so `ER308L` is recommended for `304+304`), maximizing safe-window overlap with the 20–40% arc-welding band, and minimizing distance from mid-band FN.

---

## 3. Results

### 3.1 Representative Joints and Filler Comparison (at 30% Dilution)

| Joint Preset | Filler | Schaeffler Region | WRC-1992 FN | Mode | Safe Dilution Window | Risk Status / Verdict |
| --- | --- | --- | ---: | --- | --- | --- |
| **SS304 + A36** (Pipe to Flange) | `ER308L` | `A+M+F` *(A+M >= 45%)* | OOB (`Cr_eq=16.91`) | Outside bounds | `0–22.0%` | DANGER: MARTENSITE RISK |
| **SS304 + A36** (Pipe to Flange) | **`ER309L`** | **Austenite + Ferrite (A+F)** | **6.6 FN** | **FA** | **`16.0–39.5%`** | **SAFE — RECOMMENDED** |
| **SS304 + A36** (Pipe to Flange) | `ER316L` | Austenite + Ferrite (A+F) | 1.9 FN | FA | `0–24.0%` | CAUTION: HOT CRACKING RISK |
| **SS304 + A36** (Pipe to Flange) | `ER312` | Austenite + Ferrite (A+F) | 27.7 FN | F | `48.5–55.5%` | DANGER: EXCESS FERRITE / SIGMA |
| **SS316L + SS316L** (Chemical Tank) | **`ER316L`** | **Austenite + Ferrite (A+F)** | **7.4 FN** | **FA** | **`0–87.0%`** | **SAFE — RECOMMENDED (Mo-matched)** |
| **SS304 + SS316L** (Dissimilar SS) | **`ER316L`** | **Austenite + Ferrite (A+F)** | **8.1 FN** | **FA** | **`0–100%`** | **SAFE — RECOMMENDED (Mo-matched)** |
| **SS304 + SS304** (Self-Check 1) | **`ER308L`** | **Austenite + Ferrite (A+F)** | **9.5 FN** | **FA** | **`0–100%`** | **SAFE — RECOMMENDED** |

![Schaeffler (1949) diagram comparing ER308L at 45% dilution and ER309L at 30% dilution on SS304 + A36.](../site/images/schaeffler_overview.png)

![WRC-1992 diagram plotting example welds and the ER309L dilution tie-line.](../site/images/wrc1992_overview.png)

---

## 4. Practice-Case Comparison (Published K&S 1992 Tables 1–3 & `TC-01`–`TC-06`)

### 4.1 Independent Validation vs. Kotecki & Siewert (1992) Tables 1–3

| Example ID | Description | $Cr_{eq,WRC}$ | $Ni_{eq,WRC}$ | K&S Paper FN | Digitized Pred FN | Error (FN) | Mode |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `T2-E312` | E312-16 All-Weld-Metal | 29.00 | 11.90 | 88.2 | 88.19 | −0.01 | `F` |
| `T2-CLAD30` | 30% Dilution AISI 1050 + E312-16 | 20.30 | 13.60 | 4.6 | 4.47 | −0.13 | `FA` |
| `T3-304` | AISI 304 Base Plate | 18.83 | 12.45 | 3.2 | 3.08 | −0.12 | `FA` |
| `T3-E309L` | E309L-16 All-Weld-Metal | 24.60 | 14.95 | 17.4 | 17.27 | −0.13 | `FA` |
| `T3-DISS30` | 30% Dilution 304 + A36 + E309L-16 | 20.04 | 13.39 | 4.3 | 4.11 | −0.19 | `FA` |

- **Tables 2–3 (`n = 5`):** MAE = **0.12 FN**, Max |Error| = **0.19 FN**.
- **Table 1 (`36` real measured duplex welds, Alloys `2205` & `255`):** `31/36` fall inside the drawn Fig. 6 contour envelope while `5` (`9292-622`, `9276-014`, `9292-678`, `9292-650`, `9292-358`) fall outside and are properly flagged out-of-bounds. Digitization vs. K&S's calculated FN (`n = 31`): MAE = **0.32 FN**, RMSE = **0.39 FN**, Max |Error| = **0.81 FN** (range `−0.71` to `+0.81 FN`). Against **real measured Ferritescope FN** (`n = 31`): MAE = **7.03 FN**, RMSE = **8.24 FN**, SEE (`ddof=2`) = **8.52 FN**, Max |Error| = **17.19 FN** — matching K&S (1992)'s own table error (all 36: MAE = **6.61 FN**, SEE = **8.05 FN**, vs. full-database `Std Err of Y Est = 7.94 FN`).

![Independent validation of digitized WRC-1992 Fig. 6 against Kotecki & Siewert (1992) Tables 1-3.](../site/images/ks1992_table1_validation.png)

### 4.2 Practice Cases (`data/clean/results.csv`)

Six benchmark practice cases (`data/raw/test_cases.csv`) were evaluated inside `notebooks/analysis.ipynb` and exported to `data/clean/results.csv`:

| Case ID | Joint & Filler | Dilution (%) | $Cr_{eq,WRC}$ | $Ni_{eq,WRC}$ | Region | Predicted FN | Reference FN | Error (FN) | Recommended |
| --- | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | --- |
| `TC-01` | SS304 + SS304 + ER308L | 30 | 19.72 | 11.48 | A+F | 9.53 | 9.00 | +0.53 | `ER308L` |
| `TC-02` | SS304L + SS304L + ER308L | 25 | 19.79 | 11.50 | A+F | 9.75 | 9.50 | +0.25 | `ER308L` |
| `TC-03` | SS316L + SS316L + ER316L | 30 | 20.97 | 13.51 | A+F | 7.40 | 7.00 | +0.40 | `ER316L` |
| `TC-04` | SS304 + A36 + ER309L | 30 | 19.75 | 12.39 | A+F | 6.57 | 4.30 | +2.27 | `ER309L` |
| `TC-05` | SS304 + SS316L + ER316L | 30 | 20.88 | 13.20 | A+F | 8.09 | 7.50 | +0.59 | `ER316L` |
| `TC-06` | SS304 + A36 + ER312 | 30 | 23.56 | 11.99 | A+F | 27.68 | 28.00 | −0.32 | `ER309L` |

**Overall `TC-01`–`TC-06` accuracy:** MAE = **0.73 FN**, RMSE = **1.01 FN**, Max |Error| = **2.27 FN**. Crucially, the `+2.27 FN` difference on `TC-04` arises from typical-standard versus coupon-specific carbon and nitrogen chemistries: our typical `alloys.csv` uses `C=0.045/0.160%` and `N=0.05/0.00/0.04%`, whereas K&S Table 3 reports `C=0.050/0.200%` and `N=0.040/0.004/0.060%` (which gives `4.11 FN`, error **`−0.19 FN`**).

![Predicted WRC-1992 FN versus reference/literature FN parity plot.](../site/images/fn_validation_parity.png)

---

## 5. Practical Use: Dissimilar Joint & Safe Dilution Window

For a **304 pipe welded to an A36 carbon-steel flange**, dilution strongly governs weld integrity:

![Multi-filler dilution curves for the SS304 + A36 dissimilar joint.](../site/images/dilution_explorer_304_a36.png)

- With **`ER309L`**, the weld maintains **3.0–12.0 FN** with zero martensite across **`16.0%–39.5%` dilution** — almost completely matching the `20–40%` typical arc-welding band (`6.6 FN` at `30%`, Mode `FA`).
- Above **39.5% dilution**, `ER309L` falls below 3.0 FN (hot-cracking risk), and above **47.5% dilution**, it enters martensite.
- Using **`ER308L`** directly on A36 triggers brittle martensite (`A+M+F`) right inside the arc-welding band from **`22.5%` dilution** (`A+M` at 45%–50%) and falls out of WRC-1992 bounds at 30% (`Cr_eq = 16.91 < 17.0`).
- Using **`ER312`** avoids martensite until **`56.0%`** but yields **`27.7 FN`** at 30% dilution—excessive for standard austenitic service where toughness or elevated-temperature sigma-phase stability matters.

---

## 6. Discussion and Limitations

1. **Why `ER309L` is selected for stainless-to-carbon-steel joints:** `ER309L` (~24 wt% Cr, ~12.5 wt% Ni) provides a deliberate alloy surplus relative to 304/308L. When diluted 30% by an equal-parts `SS304 + A36` melt, its elevated $Cr_{eq}$ and $Ni_{eq}$ keep the weld inside the `A+F` field at **6.6 FN** (Mode `FA`), avoiding both low-ferrite solidification cracking and brittle martensite.
2. **Effect of dilution:** Dilution pulls the weld point linearly along the tie-line toward the average base metal. In dissimilar joints with carbon steel, higher dilution lowers $Cr_{eq}$ rapidly and increases carbon pickup, collapsing the ferrite reserve and risking martensite; in practice, welders keep dilution in the 20–35% range or apply an `ER309L` buttering layer before finishing with `ER308L` or `ER316L`.
3. **Schaeffler (1949) vs. WRC-1992 (1992):** Schaeffler includes `Si`, `Mn`, and maps martensitic regions (`M`, `A+M`, `M+F`, `A+M+F`), making it indispensable for dissimilar joints outside WRC-1992 bounds. However, Schaeffler omits nitrogen (`N`) and copper (`Cu`), producing systematic errors on modern nitrogen-bearing austenitic and duplex alloys. WRC-1992 remedies this (`+20N + 0.25Cu`), removes the unreliable `Mn` term, predicts standardized magnetic FN from 0 to 100, and adds curved solidification mode boundaries (`A`, `AF`, `FA`, `F`). Using **both diagrams together** combines FN accuracy with martensite detection.
4. **Accuracy against measured Ferrite Number:** Even with exact certified weld chemistry and pixel-accurate digitization (`MAE = 0.12–0.32 FN` vs. the printed chart), real duplex welds in K&S (1992) Table 1 scatter by **SEE = 8.5 FN** (~10–25% relative scatter, matching K&S's `7.94 FN`) due to solidification segregation, arc nitrogen pickup, and magnetic probe variability. Predicted FN is therefore a design screening tool, never a substitute for calibrated AWS A4.2M / ISO 8249 Ferritescope measurement.
5. **Typical vs. maximum specification compositions and assumed nitrogen:** Standards such as ASTM A240 [6] and AWS A5.9 [5] report wide ranges or single maximum limits (e.g., `C <= 0.03 wt%`, `N` often unspecified). Computing from maximum `C` or assuming `N = 0` drastically biases `Ni_eq` (`35C`, `20N`). As demonstrated by `TC-04` (`+2.27 FN` with typical standard values vs. `−0.19 FN` with K&S Table 3's exact chemistry), small changes in `C` and `N` shift predicted FN by >2 FN. This app uses typical mid-range chemistries and applies documented assumed nitrogen values (`0.04 wt%` for unspecified stainless fillers, `0.05 wt%` for stainless base metals per Lippold & Kotecki [3]), clearly disclosed in the UI and exported sheets. Users welding critical hardware should substitute actual Mill Test Report (MTR) values via Custom Composition mode.
6. **Limits of cooling rate, multi-pass welding, and heat treatment:** Constitution diagrams assume typical arc-welding cooling rates (`SMAW`, `GTAW`, `GMAW`, `FCAW`, `SAW`). Rapid-cooling processes (laser, electron beam) suppress solid-state ferrite-to-austenite transformation and can shift solidification mode, triggering an explicit warning in the app. Multi-pass welding modifies local dilution between root, fill, and cap passes, while post-weld heat treatment (PWHT) or service at 550–900 °C can dissolve delta-ferrite into brittle sigma phase or cause carbon migration across the carbon-steel fusion boundary.

---

## 7. Conclusions

1. A complete, reproducible pipeline (`data/raw/` → `notebooks/analysis.ipynb` → `data/clean/`) and interactive Streamlit web application were built using exact Schaeffler (1949) and WRC-1992 equations, pixel-digitized Kotecki & Siewert (1992) Fig. 1 and Fig. 6 contours, planar gap-free Schaeffler polygons, and finite-envelope 2D WRC-1992 interpolation.
2. Independent digitization verification reproduces K&S (1992) Tables 2–3 to **MAE = 0.12 FN** (max **0.19 FN**) and Table 1 calculated FN to **MAE = 0.32 FN** (`31/36` in-bounds, `5` properly flagged OOB), while reproducing real Table 1 measured Ferritescope scatter (**SEE = 8.52 FN** vs. paper `7.94 FN`). Practice cases `TC-01`–`TC-06` yield **MAE = 0.73 FN**.
3. For dissimilar `SS304 + A36` joints at 30% dilution, **`ER309L`** is the safest standard filler (**6.6 FN**, Mode `FA`, `A+F`, safe dilution window **16.0%–39.5%**), clearly outperforming `ER308L` (out of WRC-1992 bounds at 30% and martensitic from 22.5%), `ER316L` (1.9 FN, hot-cracking risk), and `ER312` (27.7 FN, sigma-phase risk).
4. Always corroborate predicted FN with MTR chemistry and AWS A4.2M magnetic Ferritescope measurements, and never apply these diagrams blindly to laser/EB welds or unverified PWHT schedules.

---

## References

[1] Schaeffler, A. L. (1949). *Constitution Diagram for Stainless Steel Weld Metal.* Metal Progress, 56(11), 680–680B.  
[2] Kotecki, D. J., & Siewert, T. A. (1992). *WRC-1992 Constitution Diagram for Stainless Steel Weld Metals: A Modification of the WRC-1988 Diagram.* Welding Journal, 71(5), 171s–178s.  
[3] Lippold, J. C., & Kotecki, D. J. (2005). *Welding Metallurgy and Weldability of Stainless Steels.* John Wiley & Sons, ISBN 978-0-471-47379-4.  
[4] DeLong, W. T. (1974). *Ferrite in Austenitic Stainless Steel Weld Metal.* Welding Journal, 53(7), 273s–286s.  
[5] AWS A5.9/A5.9M. *Specification for Bare Stainless Steel Welding Electrodes and Rods.* American Welding Society.  
[6] ASTM A240/A240M. *Standard Specification for Chromium and Chromium-Nickel Stainless Steel Plate, Sheet, and Strip for Pressure Vessels and for General Applications.* ASTM International.  
[7] ASTM A36/A36M. *Standard Specification for Carbon Structural Steel.* ASTM International.  
[8] Asta, E., Ríos, J. C., & Cambiasso, F. (2018). *Análisis comparativo en la determinación de ferrita delta para aceros inoxidables austeníticos.* Matéria (Rio de Janeiro), 23(2), e-12067. DOI: `10.1590/S1517-707620180002.0347`.  
[9] Wessman, S. (2013). *Evaluation of the WRC 1992 diagram using computational thermodynamics.* Welding in the World, 57(3), 305–313. DOI: `10.1007/s40194-013-0025-7`.  
[10] Siewert, T. A., McCowan, C. N., & Olson, D. L. (1988). *Ferrite Number Prediction to 100 FN in Stainless Steel Weld Metal.* Welding Journal, 67(12), 289s–298s.
