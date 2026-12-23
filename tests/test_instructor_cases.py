"""Automated pytest suite verifying all 6 instructor tests, 3 self-checks, real K&S 1992 tables, and reports.

Run with:
    pytest -v
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.diagrams import DiagramClassifier
from app.core.metallurgy import (
    ELEMENTS,
    check_process_applicability,
    compare_and_recommend_fillers,
    compute_dilution_sweep,
    evaluate_risks,
    is_martensitic_region,
    load_alloys_df,
    mix_weld_composition,
    row_to_raw_composition,
    schaeffler_equivalents,
    validate_composition,
    validate_dilution,
    validate_thresholds,
    wrc1992_equivalents,
)
from app.core.presets import (
    generate_csv_summary,
    generate_html_report,
    generate_markdown_report,
    generate_pdf_report,
)


@pytest.fixture(scope="module")
def classifier() -> DiagramClassifier:
    return DiagramClassifier(
        schaeffler_csv=ROOT / "data" / "clean" / "schaeffler_regions.csv",
        wrc_csv=ROOT / "data" / "clean" / "wrc1992_lines.csv",
    )


@pytest.fixture(scope="module")
def alloy_dicts() -> tuple[dict[str, dict[str, float]], dict[str, dict[str, float]]]:
    df = load_alloys_df(ROOT / "data" / "clean" / "alloys.csv")
    all_alloys: dict[str, dict[str, float]] = {}
    fillers: dict[str, dict[str, float]] = {}
    for _, row in df.iterrows():
        aid = str(row["alloy_id"])
        atype = str(row["type"])
        v = validate_composition(
            row_to_raw_composition(row),
            label=aid,
            alloy_type=atype,
            allow_blank_as_zero=True,
        )
        assert v.valid, f"Database alloy {aid} failed validation: {v.errors}"
        all_alloys[aid] = v.composition
        if atype == "filler":
            fillers[aid] = v.composition
    return all_alloys, fillers


# ---------------------------------------------------------------------------
# Data Hygiene & Clean Artifact Checks
# ---------------------------------------------------------------------------
def test_clean_csv_schemas_and_blanks() -> None:
    clean_dir = ROOT / "data" / "clean"
    for fname in ["alloys.csv", "wrc1992_lines.csv", "schaeffler_regions.csv", "results.csv"]:
        assert (clean_dir / fname).exists(), f"Missing generated clean file: {fname}"

    alloys_df = pd.read_csv(clean_dir / "alloys.csv", keep_default_na=True)
    assert list(alloys_df.columns) == [
        "alloy_id", "name", "type", "c", "mn", "si", "cr", "ni", "mo", "n", "nb", "cu", "value_basis", "source"
    ]
    assert alloys_df.loc[alloys_df["type"] == "filler", "n"].isna().all()
    assert alloys_df.loc[alloys_df["alloy_id"] == "A36", ["cr", "ni", "mo", "n", "nb", "cu"]].isna().all().all()
    assert alloys_df["source"].notna().all()

    results_df = pd.read_csv(clean_dir / "results.csv")
    assert list(results_df.columns) == [
        "case_id", "creq_s", "nieq_s", "creq_wrc", "nieq_wrc", "region", "fn_predicted", "fn_measured", "recommended_filler"
    ]
    assert len(results_df) >= 5
    assert ((results_df["fn_predicted"] - results_df["fn_measured"]).abs() <= 2.5).all()


# ---------------------------------------------------------------------------
# Instructor Test 1: Custom Inputs Without Database Lookup
# ---------------------------------------------------------------------------
def test_1_custom_inputs(classifier: DiagramClassifier) -> None:
    custom_b1 = {"c": 0.04, "mn": 1.4, "si": 0.5, "cr": 18.2, "ni": 8.5, "mo": 0.1, "n": 0.05, "nb": 0.0, "cu": 0.15}
    custom_b2 = {"c": 0.18, "mn": 0.9, "si": 0.25, "cr": 0.0, "ni": 0.0, "mo": 0.0, "n": 0.0, "nb": 0.0, "cu": 0.0}
    custom_fl = {"c": 0.02, "mn": 1.8, "si": 0.4, "cr": 24.2, "ni": 12.6, "mo": 0.2, "n": 0.04, "nb": 0.0, "cu": 0.1}

    vb1 = validate_composition(custom_b1, "Custom B1", "base")
    vb2 = validate_composition(custom_b2, "Custom B2", "base")
    vfl = validate_composition(custom_fl, "Custom Filler", "filler")
    assert vb1.valid and vb2.valid and vfl.valid

    weld = mix_weld_composition(vb1.composition, vb2.composition, vfl.composition, 0.28)
    cs, ns = schaeffler_equivalents(weld)
    cw, nw = wrc1992_equivalents(weld)
    region = classifier.classify_schaeffler(cs, ns)
    wrc = classifier.predict_wrc1992(cw, nw)

    assert "Outside" not in region
    assert wrc["in_bounds"] and wrc["fn"] is not None and wrc["fn"] > 0.0


# ---------------------------------------------------------------------------
# Instructor Test 2: Exact Analytical Equivalents & Dilution (< 1e-6)
# ---------------------------------------------------------------------------
def test_2_equivalents_and_dilution_exact() -> None:
    b1 = {"c": 0.05, "mn": 1.60, "si": 0.60, "cr": 18.00, "ni": 8.50, "mo": 0.30, "n": 0.06, "nb": 0.40, "cu": 0.20}
    b2 = {"c": 0.15, "mn": 1.00, "si": 0.20, "cr": 0.20, "ni": 0.10, "mo": 0.10, "n": 0.00, "nb": 0.00, "cu": 0.00}
    fl = {"c": 0.02, "mn": 1.80, "si": 0.40, "cr": 24.00, "ni": 13.00, "mo": 0.50, "n": 0.04, "nb": 0.20, "cu": 0.40}
    d = 0.30

    expected_weld = {el: d * 0.5 * (b1[el] + b2[el]) + (1.0 - d) * fl[el] for el in ELEMENTS}
    weld = mix_weld_composition(b1, b2, fl, d)
    for el in ELEMENTS:
        assert math.isclose(weld[el], expected_weld[el], abs_tol=1e-12)

    cs_exp = expected_weld["cr"] + expected_weld["mo"] + 1.5 * expected_weld["si"] + 0.5 * expected_weld["nb"]
    ns_exp = expected_weld["ni"] + 30.0 * expected_weld["c"] + 0.5 * expected_weld["mn"]
    cs, ns = schaeffler_equivalents(weld)
    assert math.isclose(cs, cs_exp, abs_tol=1e-12)
    assert math.isclose(ns, ns_exp, abs_tol=1e-12)

    cw_exp = expected_weld["cr"] + expected_weld["mo"] + 0.7 * expected_weld["nb"]
    nw_exp = expected_weld["ni"] + 35.0 * expected_weld["c"] + 20.0 * expected_weld["n"] + 0.25 * expected_weld["cu"]
    cw, nw = wrc1992_equivalents(weld)
    assert math.isclose(cw, cw_exp, abs_tol=1e-12)
    assert math.isclose(nw, nw_exp, abs_tol=1e-12)


# ---------------------------------------------------------------------------
# Instructor Test 3: Schaeffler Fig. 1 Regions & WRC-1992 Fig. 6 Modes
# ---------------------------------------------------------------------------
def test_3_diagram_regions_and_modes(classifier: DiagramClassifier) -> None:
    schaeffler_checks = [
        (5.0, 5.0, "Martensite (M)"),
        (10.0, 14.0, "Austenite + Martensite (A+M)"),
        (16.0, 24.0, "Austenite (A)"),
        (25.0, 14.0, "Austenite + Ferrite (A+F)"),
        (32.0, 3.0, "Ferrite (F)"),
        (13.0, 2.5, "Martensite + Ferrite (M+F)"),
        (19.0, 7.0, "Austenite + Martensite + Ferrite (A+M+F)"),
        (45.0, 10.0, "Outside"),
    ]
    for cr, ni, expected in schaeffler_checks:
        got = classifier.classify_schaeffler(cr, ni)
        if expected == "Outside":
            assert "Outside" in got
        else:
            assert got == expected, f"({cr}, {ni}) expected {expected}, got {got}"

    # Verify WRC-1992 Fig. 6 solidification modes against digitized dash-dot boundaries
    mode_checks = [
        (18.0, 16.0, "A"),   # left of A/AF
        (19.5, 14.2, "AF"),  # between A/AF and AF/FA
        (20.0, 12.2, "FA"),  # between AF/FA and FA/F
        (25.0, 12.0, "F"),   # right of FA/F
    ]
    for cr, ni, exp_mode in mode_checks:
        res = classifier.predict_wrc1992(cr, ni)
        assert res["in_bounds"] and res["mode"] == exp_mode, f"({cr},{ni}) got {res['mode']}, expected {exp_mode}"


# ---------------------------------------------------------------------------
# Instructor Test 4: REAL Kotecki & Siewert (1992) Tables 1, 2 & 3 (±1.0 FN!)
# ---------------------------------------------------------------------------
def test_4_wrc1992_vs_published_kotecki_siewert_1992(classifier: DiagramClassifier) -> None:
    # 13 independent published points directly from Kotecki & Siewert (1992)
    # Welding Journal 71(5): 173-s (Table 1) & 174-s (Tables 2 & 3) — NO circularity!
    published_refs = [
        ("T3 AISI 304",         18.83, 12.45,  3.2),
        ("T3 30% Dissimilar",   20.04, 13.39,  4.3),
        ("T2 30% Cladding",     20.30, 13.60,  4.6),
        ("T3 E309L-16 AWM",     24.60, 14.95, 17.4),
        ("T1 9276-854 (2205)",  23.13, 10.81, 36.0),
        ("T1 9276-999 (2205)",  25.25, 12.57, 39.0),
        ("T1 9276-996 (2205)",  25.33, 12.24, 45.0),
        ("T1 9292-109 (2205)",  24.75, 11.70, 46.0),
        ("T1 9276-998 (2205)",  25.79, 12.57, 46.0),
        ("T1 9276-863 (2205)",  25.63, 11.44, 61.0),
        ("T1 9276-055 (255)",   28.71, 12.78, 73.0),
        ("T2 E312-16 AWM",      29.00, 11.90, 88.2),
        ("T1 9292-202 (255)",   28.19, 10.66, 99.0),
    ]
    assert len(published_refs) >= 8
    for label, cr, ni, fn_paper in published_refs:
        res = classifier.predict_wrc1992(cr, ni)
        assert res["in_bounds"] and res["fn"] is not None, f"{label} unexpectedly OOB"
        assert abs(res["fn"] - fn_paper) <= 1.0, (
            f"{label} ({cr}, {ni}): paper={fn_paper}, pred={res['fn']:.2f}"
        )

    # Confirm out-of-bounds carbon steel / low-Cr_eq dissimilar weld detection
    oob = classifier.predict_wrc1992(16.9, 10.6)
    assert not oob["in_bounds"] and oob["fn"] is None

    # Confirm finite high-Cr_eq envelope of K&S 1992 Fig. 6 (e.g., Table 1 weld 9292-622 lies outside drawn lines)
    oob_env = classifier.predict_wrc1992(28.61, 15.81)
    assert not oob_env["in_bounds"] and oob_env["fn"] is None


# ---------------------------------------------------------------------------
# Instructor Test 5: Filler Recommendation Logic
# ---------------------------------------------------------------------------
def test_5_recommendation_logic(
    classifier: DiagramClassifier,
    alloy_dicts: tuple[dict[str, dict[str, float]], dict[str, dict[str, float]]],
) -> None:
    alloys, fillers = alloy_dicts

    rec_304_a36 = compare_and_recommend_fillers(
        base1=alloys["SS304"],
        base2=alloys["A36"],
        dilution_percent=30.0,
        fillers=fillers,
        classifier=classifier,
        base1_name="SS304",
        base2_name="A36",
    )
    assert rec_304_a36["recommended_filler"] == "ER309L"
    assert "ER309L" in rec_304_a36["justification"]
    assert "ER308L" in rec_304_a36["justification"]

    rec_316l = compare_and_recommend_fillers(
        base1=alloys["SS316L"],
        base2=alloys["SS316L"],
        dilution_percent=30.0,
        fillers=fillers,
        classifier=classifier,
        base1_name="SS316L",
        base2_name="SS316L",
    )
    assert rec_316l["recommended_filler"] == "ER316L"
    assert "Mo" in rec_316l["justification"]


# ---------------------------------------------------------------------------
# Instructor Test 6: Robustness & Graceful Validation (No Unhandled Exceptions)
# ---------------------------------------------------------------------------
def test_6_robustness_validation() -> None:
    neg = {"c": -0.02, "mn": 1.5, "si": 0.5, "cr": 18.0, "ni": 8.0}
    assert not validate_composition(neg, "NegTest").valid

    over = {"c": 0.05, "mn": 2.0, "si": 1.0, "cr": 60.0, "ni": 50.0}
    v_over = validate_composition(over, "OverTest")
    assert not v_over.valid and any("exceeds 100" in e for e in v_over.errors)

    miss = {"c": None, "mn": 1.5, "si": 0.5, "cr": float("nan"), "ni": 8.0}
    v_miss = validate_composition(miss, "MissingTest")
    assert not v_miss.valid and len(v_miss.errors) >= 2

    assert not validate_dilution(-5.0)[0]
    assert not validate_dilution(120.0)[0]
    assert not validate_dilution(float("nan"))[0]
    assert validate_dilution(30.0)[0]

    assert not validate_thresholds(12.0, 3.0)[0]
    assert not validate_thresholds(-1.0, 10.0)[0]

    assert check_process_applicability("Laser / Electron Beam (Rapid Cooling)") is not None
    assert check_process_applicability("GTAW (TIG)") is None


# ---------------------------------------------------------------------------
# Mandatory Self-Checks 1–3
# ---------------------------------------------------------------------------
def test_self_checks_1_to_3(
    classifier: DiagramClassifier,
    alloy_dicts: tuple[dict[str, dict[str, float]], dict[str, dict[str, float]]],
) -> None:
    alloys, _ = alloy_dicts

    # Self-Check 1: 304 + 304 + ER308L @ 30% -> small positive FN (within 3–12 FN) in A+F
    w1 = mix_weld_composition(alloys["SS304"], alloys["SS304"], alloys["ER308L"], 0.30)
    r1 = classifier.classify_schaeffler(*schaeffler_equivalents(w1))
    f1 = classifier.predict_wrc1992(*wrc1992_equivalents(w1))
    assert r1 == "Austenite + Ferrite (A+F)"
    assert f1["in_bounds"] and 3.0 <= f1["fn"] <= 12.0

    # Self-Check 2: 304 + A36 ER308L enters martensite at >= 30% dilution; ER309L stays safe at 30%
    sw308 = compute_dilution_sweep(alloys["SS304"], alloys["A36"], alloys["ER308L"], classifier, step_pct=0.5)
    assert sw308["martensite_onset_pct"] is not None and sw308["martensite_onset_pct"] <= 35.0

    w309 = mix_weld_composition(alloys["SS304"], alloys["A36"], alloys["ER309L"], 0.30)
    r309 = classifier.classify_schaeffler(*schaeffler_equivalents(w309))
    f309 = classifier.predict_wrc1992(*wrc1992_equivalents(w309))
    assert not is_martensitic_region(r309) and f309["in_bounds"] and 3.0 <= f309["fn"] <= 12.0

    # Self-Check 3: Raising C or N monotonically raises Ni_eq and lowers FN
    base = dict(alloys["ER308L"])
    c_fns = []
    for c_val in [0.01, 0.03, 0.06, 0.09]:
        t = dict(base); t["c"] = c_val
        c_fns.append(classifier.predict_wrc1992(*wrc1992_equivalents(t))["fn"])
    assert c_fns == sorted(c_fns, reverse=True) and c_fns[0] > c_fns[-1]

    n_fns = []
    for n_val in [0.02, 0.05, 0.08, 0.12]:
        t = dict(base); t["n"] = n_val
        n_fns.append(classifier.predict_wrc1992(*wrc1992_equivalents(t))["fn"])
    assert n_fns == sorted(n_fns, reverse=True) and n_fns[0] > n_fns[-1]


# ---------------------------------------------------------------------------
# Report Export Smoke Test (PDF, HTML, Markdown, CSV)
# ---------------------------------------------------------------------------
def test_report_generators_smoke(
    classifier: DiagramClassifier,
    alloy_dicts: tuple[dict[str, dict[str, float]], dict[str, dict[str, float]]],
) -> None:
    alloys, fillers = alloy_dicts
    weld = mix_weld_composition(alloys["SS304"], alloys["A36"], alloys["ER309L"], 0.30)
    reg = classifier.classify_schaeffler(*schaeffler_equivalents(weld))
    cw, nw = wrc1992_equivalents(weld)
    wrc = classifier.predict_wrc1992(cw, nw)
    risk = evaluate_risks(reg, wrc["fn"], wrc["mode"], wrc["in_bounds"], cw, nw, weld, 3.0, 12.0, "SMAW (MMA)")
    rec = compare_and_recommend_fillers(alloys["SS304"], alloys["A36"], 30.0, fillers, classifier, base1_name="SS304", base2_name="A36")
    eq_tbl = pd.DataFrame([{"Material": "Weld", "Cr_eq_S": 20.39, "Ni_eq_S": 12.20, "Cr_eq_WRC": cw, "Ni_eq_WRC": nw}])

    kwargs = dict(
        base1_name="SS304", base2_name="A36", filler_name="ER309L", process="SMAW (MMA)",
        dilution_pct=30.0, fn_min=3.0, fn_max=12.0, weld_comp=weld, eq_table=eq_tbl,
        weld_region=reg, wrc_res=wrc, safe_window_text="Safe dilution window",
        comparison_df=rec["comparison_df"], recommended_filler=rec["recommended_filler"],
        justification=rec["justification"], risk=risk, assumptions=["ER309L N assumed 0.04 wt%"],
    )
    pdf_bytes = generate_pdf_report(**kwargs)
    assert pdf_bytes.startswith(b"%PDF") and len(pdf_bytes) > 1500
    assert "Stainless Steel Filler Selection Sheet" in generate_html_report(**kwargs)
    assert "ER309L" in generate_markdown_report(**kwargs)
    assert "weld_composition" in generate_csv_summary(
        "SS304", "A36", "ER309L", "SMAW (MMA)", 30.0, weld, eq_tbl, rec["comparison_df"], reg, wrc, "window", "ER309L"
    )
