# User Manual — Stainless Steel Filler Selector (MME-429(L) Group 4)

## 1. What the App Does

The **Stainless Steel Filler Selector** predicts weld-metal microstructure and Ferrite Number (FN) from base-metal and filler compositions (`wt%`) using pixel-digitized **Schaeffler (1949)** and **WRC-1992 (Kotecki & Siewert, 1992)** constitution diagrams. It plots dilution tie-lines, sweeps dilution from 0% to 100% to report the safe dilution window, compares four AWS A5.9 fillers (`ER308L`, `ER309L`, `ER316L`, `ER312`), states hot-cracking, martensite, excess-ferrite, and sigma-phase risks explicitly in words, and exports printable Filler Selection Sheets (PDF, HTML, Markdown, CSV).

## 2. How to Open (No Installation Needed)

- **Deployed Web App:** Open the live `App:` URL in `docs/2_URL.txt` in any modern browser (Chrome, Firefox, Edge, Safari) — no Python setup or login required.
- **Local Option:** Run `pip install -r requirements.txt` and `streamlit run app/app.py` from the repository root.
- **File Uploads:** No file upload is required; custom chemistries are entered directly in the sidebar.

## 3. Input Reference

| Input Control | Meaning | Unit | Allowed Range / Options |
| --- | --- | --- | --- |
| **Real-Joint Preset** | Loads standard base metals, filler, dilution, and process | — | `304 Pipe to Carbon-Steel Flange`, `316L Chemical Tank`, `304 to 316L Dissimilar Stainless Joint`, `Custom Joint` |
| **Base Metal 1 / Base Metal 2** | Alloys being joined | — | `SS304`, `SS304L`, `SS316L`, `A36`, or `Custom Composition` |
| **Filler Metal** | Candidate welding wire/rod | — | `ER308L`, `ER309L`, `ER316L`, `ER312`, or `Custom Composition` |
| **Custom Chemistry** (`C, Mn, Si, Cr, Ni, Mo, N, Nb, Cu`) | Elemental weight percentages (`Mo, N, Nb, Cu` optional) | `wt%` | `>= 0.0`, finite, sum `<= 100.0 wt%` |
| **Dilution Slider / Numeric Box** | Fraction of base-metal melt in weld pool | `%` | `0.0–100.0%` (typical arc band: `20–40%`; default `30.0%`) |
| **Welding Process** | Arc process or rapid-cooling warning trigger | — | `SMAW`, `GTAW`, `GMAW`, `FCAW`, `SAW`, `Laser / Electron Beam (Rapid Cooling)` |
| **Safe FN Thresholds** (expander) | Adjustable hot-cracking & toughness limits | `FN` | `0 <= Min < Max <= 100` (defaults: `3.0 FN` / `12.0 FN`) |
| **Override Assumed N** (expander) | Nitrogen used only when `N` is blank | `wt%` | `0.000–0.500 wt%` (defaults: `0.04` fillers, `0.05` SS bases) |

## 4. Reading the 7 Output Tabs

1. **Equivalents & Chemistry:** Schaeffler and WRC-1992 `Cr_eq`/`Ni_eq` (`wt% eq.`), Base/Filler/Weld table, diluted weld composition (`wt%`), and an explicit disclosure of any assumed nitrogen or blank elements.
2. **Schaeffler Diagram:** Interactive 7-field plot (`A`, `A+F`, `F`, `M`, `A+M`, `M+F`, `A+M+F`), tie-line, weld star marker, and text badge naming martensite risk.
3. **WRC-1992 Diagram:** Pixel-digitized Fig. 6 iso-FN contours (`0–100 FN`, `Cr_eq 17–31`, `Ni_eq 9–18`), solidification boundaries (`A`, `AF`, `FA`, `F`), predicted FN, and out-of-bounds alerts.
4. **Dilution Explorer:** Predicted FN across `0%–100%` dilution with shaded safe FN band, typical `20–40%` arc band, current dilution line, martensite-onset marker, and Safe Dilution Window in words.
5. **Filler Comparison:** Table evaluating `ER308L`, `ER309L`, `ER316L`, and `ER312` with explicit `Recommendation Verdict` (`RECOMMENDED`, `NOT RECOMMENDED`, etc.) and written engineering justification.
6. **Risk Panel:** Four text-rated cards (`SAFE`, `CAUTION`, `DANGER`) for Hot Cracking, Martensite Formation, Excess Ferrite, and Sigma-Phase Embrittlement.
7. **Selection Sheet:** One-click downloads in **PDF**, **print-ready HTML**, **Markdown**, and **CSV** containing inputs, results, risks, limitations, and citations.

## 5. Worked Example: 304 Pipe to Carbon-Steel Flange

1. Click **`304 Pipe to Carbon-Steel Flange`** (`SS304`, `A36`, `ER309L`, `30.0%` dilution, `SMAW (MMA)`).
2. Check the KPI strip: **Schaeffler Region = `Austenite + Ferrite (A+F)`**, **WRC-1992 = `6.6 FN` (Mode `FA`)**, **Recommended = `ER309L`**, **Overall Risk = `SAFE`**.
3. Open **Tab 2 (Schaeffler)** and **Tab 3 (WRC-1992)** to confirm `ER309L` stays far from martensite, while **`ER308L`** at `45%` enters **`Austenite + Martensite (A+M)`**. *(Generated reference diagrams below; live browser UI screenshots can be swapped in after Streamlit Cloud deployment.)*

![Schaeffler worked-example plot: SS304 + A36 with ER309L at 30% dilution (6.6 FN, safe A+F) vs. ER308L at 45% (A+M martensite).](../site/images/schaeffler_overview.png)

4. Open **Tab 4 (Dilution Explorer)**: confirm **`ER309L`** has a **`16.0%–39.5%`** safe dilution window (martensite onset **`47.5%`**), whereas **`ER308L`** enters martensite at **`22.5%`** and **`ER312`** gives **`27.7 FN`** at `30%`.

![Dilution Explorer worked-example curves for SS304 + A36 comparing ER308L, ER309L, ER316L, and ER312.](../site/images/dilution_explorer_304_a36.png)

5. Test **`ER308L` at `45%` dilution** to verify the WRC-1992 out-of-bounds banner and `DANGER: MARTENSITE RISK` alert. Switch back to **`ER309L` at `30%`** and download the **PDF** in **Tab 7 (Selection Sheet)**.

## 6. Limitations

- Valid for standard **arc-welding processes only** (`SMAW`, `GTAW`, `GMAW`, `FCAW`, `SAW`) — **not** laser or electron beam welding.
- Results depend on actual chemical composition and arc nitrogen pickup; assumed nitrogen significantly affects predicted FN.
- Always confirm actual weld-metal FN experimentally with a calibrated magnetic gauge (**Ferritescope per AWS A4.2M / ISO 8249**).

## 7. Troubleshooting Warning & Error Messages

| App Message / Banner | Likely Cause | Action to Fix |
| --- | --- | --- |
| `... cannot be negative` | Negative `wt%` entered in Custom mode | Enter a non-negative number (`>= 0.0 wt%`). |
| `Sum of entered elements (...) exceeds 100.00 wt%` | Decimal/unit typo (e.g., `185` vs `18.5`) | Re-check decimal points in `wt%`. |
| `Required element ... is missing / NaN` | Mandatory element (`C, Mn, Si, Cr, Ni`) cleared | Provide a valid numeric `wt%` value. |
| `Dilution (...) outside 0% to 100%` | Invalid dilution entered | Reset dilution within `0–100%` (typical: `20–40%`). |
| `Minimum safe FN must be strictly less than maximum` | Threshold expander inverted | Set `Min FN < Max FN` (default: `3.0` / `12.0`). |
| `PROCESS APPLICABILITY WARNING` | `Laser / Electron Beam` selected | Use an arc process or verify by metallography & Ferritescope. |
| `Outside WRC-1992 diagram bounds` | Point outside `Cr_eq 17–31`, `Ni_eq 9–18`, or Fig. 6 envelope | Check Tab 2 (Schaeffler) for martensite; select `ER309L`. |
| `CAUTION: HOT CRACKING RISK` | Predicted FN `< Min FN` or Mode `A`/`AF` | Pick a higher-ferrite filler or lower base dilution. |
| `DANGER: MARTENSITE RISK` | Weld in `M`, `A+M`, `M+F`, or `A+M+F` | Switch from `ER308L`/`ER316L` to `ER309L`; reduce dilution. |
| `DANGER: EXCESS FERRITE / SIGMA RISK` | Predicted FN `> Max FN` (e.g., `ER312` at 30%) | Choose `ER309L` or adjust dilution for service toughness. |
