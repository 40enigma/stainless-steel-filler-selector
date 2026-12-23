# MME-429(L) Group 4 — Stainless Steel Filler Selector (Schaeffler & WRC-1992)

Reproducible engineering analysis pipeline, interactive **Streamlit** web application, **Quarto** website, and submission documentation package for predicting stainless steel weld-metal microstructure and Ferrite Number (FN) using the **Schaeffler (1949)** and **WRC-1992 (Kotecki & Siewert, 1992)** constitution diagrams.

---

## Key Features

- **Exact Governing Equations (wt%):**
  - Schaeffler (1949): $Cr_{eq} = Cr + Mo + 1.5\,Si + 0.5\,Nb$, $Ni_{eq} = Ni + 30\,C + 0.5\,Mn$
  - WRC-1992 (1992): $Cr_{eq} = Cr + Mo + 0.7\,Nb$, $Ni_{eq} = Ni + 35\,C + 20\,N + 0.25\,Cu$
  - Dilution mix ($D \in [0, 1]$): $\mathrm{Weld}_i = D \cdot \frac{1}{2}(\mathrm{Base1}_i + \mathrm{Base2}_i) + (1 - D) \cdot \mathrm{Filler}_i$
- **Pixel-Digitized Official Diagrams (No Copyrighted Scans):**
  - `data/raw/wrc1992_lines_raw.csv`: extracted from the official free AWS *Welding Journal* archive PDF of **Kotecki & Siewert (1992), Fig. 6** (`Cr_eq 17.0–31.0`, `Ni_eq 9.0–18.0`, 30 iso-FN lines `0–100 FN` + 3 solidification boundaries `A/AF`, `AF/FA`, `FA/F`).
  - `data/raw/schaeffler_regions_raw.csv`: extracted from **Kotecki & Siewert (1992), Fig. 1 (Curve 438055)** — 7 exact polygons tiling `[0, 40] × [0, 30]` (`area = 1200.0`, zero gaps, zero overlaps).
- **All 7 Required Web App Outputs:** Equivalents & weld chemistry, interactive Schaeffler diagram (`Adapted from Schaeffler (1949)`), interactive WRC-1992 diagram with 0–100 iso-FN contours & solidification modes (`Adapted from Kotecki & Siewert (1992)`), 0–100% Dilution Explorer & Safe Dilution Window, AWS A5.9 filler comparison (`ER308L`, `ER309L`, `ER316L`, `ER312`) with written engineering justification, 4-mode explicit-text Risk Panel, and downloadable Filler Selection Sheets (**PDF, HTML, Markdown, CSV**).
- **Real-Joint Presets:** `304 Pipe to Carbon-Steel Flange`, `316L Chemical Tank`, `304 to 316L Dissimilar Stainless Joint`, and `Custom Joint` with editable chemistry.
- **Safety & Accessibility:** Input validation halts gracefully on negative wt%, sums > 100%, NaN/missing required elements, and out-of-range dilution. Every risk badge, status, and verdict is stated in words (never colour alone). Prominent warning for rapid-cooling processes (`Laser / Electron Beam`).

---

## Repository Layout

```text
├── .github/workflows/
│   └── deploy-quarto.yml         # Automated Quarto build & GitHub Pages deploy
├── data/
│   ├── raw/                      # Immutable source tables (ASTM A240/A36, AWS A5.9, digitized Fig. 1 & 6, K&S 1992 Tables 1–3)
│   ├── clean/                    # Generated ONLY by notebooks/analysis.ipynb
│   └── data_dictionary.md        # Every file, column, unit, type, source, & nitrogen policy
├── notebooks/
│   └── analysis.ipynb            # Cleans raw->clean, runs self-checks 1-3, validates K&S 1992 Tables 1-3 & TC-01..06, saves plots
├── app/
│   ├── __init__.py
│   ├── core/
│   │   ├── metallurgy.py         # Equivalents, dilution, validation, risk engine, recommender
│   │   ├── diagrams.py           # Schaeffler point-in-polygon, WRC-1992 2D interpolation, plotting
│   │   └── presets.py            # Joint presets & PDF/HTML/MD/CSV Selection Sheet generators
│   └── app.py                    # Main Streamlit application
├── site/                         # Quarto website for GitHub Pages (+ exported site/images/*.png)
├── docs/                         # Report & User Manual drafts, export_docs.py, build_submission_zip.py, DOCX/PDF, 2_URL.txt
├── tests/
│   └── test_instructor_cases.py  # Automated pytest suite (6 instructor tests + 13 real K&S 1992 checks + self-checks)
├── requirements.txt
└── README.md
```

---

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the reproducible analysis notebook (generates data/clean/* and site/images/*)
jupyter nbconvert --to notebook --execute --inplace notebooks/analysis.ipynb

# 3. Run the automated verification suite
pytest -v

# 4. Launch the interactive Streamlit web app
streamlit run app/app.py

# 5. Export submission report (DOCX/PDF) and user manual (PDF), then assemble ZIP
python3 docs/export_docs.py
python3 docs/build_submission_zip.py
```

### Quarto Website (GitHub Pages)
Push to `main` with GitHub Pages set to **GitHub Actions** — `.github/workflows/deploy-quarto.yml` renders `site/` automatically. Locally (if Quarto is installed):
```bash
cd site && quarto render
```

---

## Validation Summary

- **Kotecki & Siewert (1992) Tables 2–3 (`n = 5` worked examples):** MAE = **0.12 FN**, Max |Error| = **0.19 FN**.
- **Kotecki & Siewert (1992) Table 1 (`31/36` in-bounds duplex welds, `5` properly flagged OOB):** digitization vs. paper calculated FN MAE = **0.32 FN** (Max `0.81 FN`); vs. real measured Ferritescope FN MAE = **7.03 FN** (SEE = **8.52 FN**, vs. paper's full-database `Std Err of Y Est = 7.94 FN`).
- **Practice cases (`data/clean/results.csv`, `TC-01`–`TC-06`):** MAE = **0.73 FN**, RMSE = **1.01 FN**, Max |Error| = **2.27 FN**.

## Limitations

Valid for standard arc welding (`SMAW`, `GTAW`, `GMAW`, `FCAW`, `SAW`) only — not rapid-cooling laser/electron-beam welding. Always confirm actual weld-metal FN by calibrated magnetic measurement (e.g., Ferritescope per AWS A4.2M / ISO 8249).
