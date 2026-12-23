"""MME-429(L) Group 4 — Stainless Steel Filler Selector (Schaeffler & WRC-1992).

Run locally with:
    streamlit run app/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

# Ensure app directory is importable regardless of working directory or Streamlit sys.path handling
# (Avoids `import app.core` colliding with `app/app.py` when launched via `streamlit run app/app.py`.)
APP_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = APP_DIR.parent
for _p in (str(APP_DIR), str(PROJECT_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from core.diagrams import (
    DiagramClassifier,
    plot_dilution_plotly,
    plot_schaeffler_plotly,
    plot_wrc1992_plotly,
)
from core.metallurgy import (
    ASSUMED_N_BASE_SS_WT,
    ASSUMED_N_FILLER_WT,
    ELEMENTS,
    ELEMENT_LABELS,
    ELEMENT_SYMBOLS,
    average_base_composition,
    check_process_applicability,
    compare_and_recommend_fillers,
    compute_dilution_sweep,
    evaluate_risks,
    load_alloys_df,
    mix_weld_composition,
    row_to_raw_composition,
    schaeffler_equivalents,
    validate_composition,
    validate_dilution,
    validate_thresholds,
    wrc1992_equivalents,
)
from core.presets import (
    CITATIONS_LIST,
    LIMITATIONS_TEXT,
    PRESETS,
    PROCESS_OPTIONS,
    generate_csv_summary,
    generate_html_report,
    generate_markdown_report,
    generate_pdf_report,
)

# ---------------------------------------------------------------------------
# Page Config & Custom Accessible Styling
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Stainless Steel Filler Selector | MME-429(L) Group 4",
    page_icon="🔥",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
      .limit-banner {
        background: #f1f5f9;
        border-left: 5px solid #1e3a8a;
        padding: 10px 14px;
        border-radius: 4px;
        font-size: 0.90rem;
        color: #0f172a;
        margin-bottom: 12px;
      }
      .badge-safe {
        display: inline-block; padding: 3px 10px; border-radius: 4px;
        background: #dcfce7; border: 1px solid #15803d; color: #14532d;
        font-weight: 700; font-size: 0.85rem;
      }
      .badge-caution {
        display: inline-block; padding: 3px 10px; border-radius: 4px;
        background: #fef3c7; border: 1px solid #b45309; color: #78350f;
        font-weight: 700; font-size: 0.85rem;
      }
      .badge-danger {
        display: inline-block; padding: 3px 10px; border-radius: 4px;
        background: #fee2e2; border: 1px solid #b91c1c; color: #7f1d1d;
        font-weight: 700; font-size: 0.85rem;
      }
      .risk-card {
        border: 1px solid #cbd5e1; border-radius: 6px; padding: 12px 14px;
        background: #ffffff; color: #0f172a; margin-bottom: 10px;
      }
      .footer-cite {
        margin-top: 28px; padding-top: 12px; border-top: 1px solid #cbd5e1;
        font-size: 0.82rem; color: inherit; opacity: 0.82;
      }
      .eq-card {
        border: 1px solid #cbd5e1; border-radius: 6px; padding: 10px 12px;
        background: #f8fafc;
      }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def get_alloys() -> pd.DataFrame:
    return load_alloys_df()


@st.cache_resource
def get_classifier() -> DiagramClassifier:
    return DiagramClassifier()


def _badge_html(status: str, text: Optional[str] = None) -> str:
    label = text if text is not None else status
    if status == "SAFE":
        cls = "badge-safe"
    elif status == "DANGER":
        cls = "badge-danger"
    else:
        cls = "badge-caution"
    return f'<span class="{cls}">{label}</span>'


def _apply_preset(preset_name: str) -> None:
    p = PRESETS[preset_name]
    st.session_state["preset_choice"] = preset_name
    st.session_state["preset_selector_ui"] = preset_name
    st.session_state["base1_choice"] = p["base1"]
    st.session_state["base2_choice"] = p["base2"]
    st.session_state["filler_choice"] = p["filler"]
    st.session_state["dilution_slider"] = float(p["dilution_percent"])
    st.session_state["dilution_num"] = float(p["dilution_percent"])
    st.session_state["process_choice"] = p["process"]


def _on_preset_select() -> None:
    _apply_preset(st.session_state["preset_selector_ui"])


def _sync_from_slider() -> None:
    st.session_state["dilution_num"] = float(st.session_state["dilution_slider"])


def _sync_from_num() -> None:
    val = float(st.session_state["dilution_num"])
    if 0.0 <= val <= 100.0:
        st.session_state["dilution_slider"] = val


def _init_state() -> None:
    if "preset_choice" not in st.session_state:
        _apply_preset("304 Pipe to Carbon-Steel Flange")


def _custom_composition_inputs(prefix: str, defaults: Dict[str, Optional[float]]) -> Dict[str, Any]:
    """Render compact editable wt% inputs allowing blank optional elements and negative-test entry."""
    st.caption(f"Enter **{prefix}** chemical composition (`wt%`). Leave optional elements (`Mo, N, Nb, Cu`) blank if unreported.")
    comp: Dict[str, Any] = {}
    cols = st.columns(3)
    for idx, el in enumerate(ELEMENTS):
        col = cols[idx % 3]
        sym = ELEMENT_SYMBOLS[el]
        dval = defaults.get(el)
        key = f"{prefix}_{el}_txt"
        default_str = "" if dval is None else f"{float(dval):.3f}"
        raw_txt = col.text_input(
            f"{sym} (wt%)",
            value=default_str,
            key=key,
            help=f"{ELEMENT_LABELS[el]} in weight percent (wt%).",
        )
        stripped = raw_txt.strip()
        if stripped == "":
            comp[el] = None
        else:
            comp[el] = stripped  # validated gracefully by validate_composition()
    return comp


def _resolve_alloy_input(
    role_label: str,
    choice: str,
    alloy_map: Dict[str, pd.Series],
    alloy_type: str,
    assumed_n_override: Optional[float],
    expander_prefix: str,
) -> Tuple[str, Dict[str, Any], bool]:
    """Return (display_name, raw_comp_dict, allow_blank_as_zero)."""
    if choice == "Custom Composition":
        fallback = {"c": 0.03, "mn": 1.5, "si": 0.5, "cr": 19.0, "ni": 10.0, "mo": None, "n": None, "nb": None, "cu": None}
        with st.sidebar.expander(f"Custom {role_label} Chemistry (wt%)", expanded=True):
            raw_comp = _custom_composition_inputs(expander_prefix, fallback)
        return f"Custom {role_label}", raw_comp, False

    row = alloy_map[choice]
    raw_comp = row_to_raw_composition(row)
    return f"{choice} ({row['name']})", raw_comp, True


# ---------------------------------------------------------------------------
# Main App
# ---------------------------------------------------------------------------
def main() -> None:
    _init_state()
    alloys_df = get_alloys()
    classifier = get_classifier()

    base_rows = alloys_df[alloys_df["type"] == "base"]
    filler_rows = alloys_df[alloys_df["type"] == "filler"]
    alloy_map = {str(r["alloy_id"]): r for _, r in alloys_df.iterrows()}

    base_options = [str(x) for x in base_rows["alloy_id"].tolist()] + ["Custom Composition"]
    filler_options = [str(x) for x in filler_rows["alloy_id"].tolist()] + ["Custom Composition"]

    # Header
    st.title("Stainless Steel Filler Selector (Schaeffler & WRC-1992)")
    st.caption("MME-429(L) Materials Engineering Lab-VI — Group 4 | Constitution Diagrams, Dilution Explorer & Risk Evaluation")

    # Always-visible limitations banner (mandatory)
    st.markdown(
        f'<div class="limit-banner"><strong>Applicability &amp; Limitations:</strong> {LIMITATIONS_TEXT}</div>',
        unsafe_allow_html=True,
    )

    # -----------------------------------------------------------------------
    # Sidebar Controls
    # -----------------------------------------------------------------------
    st.sidebar.header("Joint & Welding Inputs")

    preset_names = list(PRESETS.keys())
    if "preset_selector_ui" not in st.session_state:
        st.session_state["preset_selector_ui"] = st.session_state.get("preset_choice", preset_names[0])
    selected_preset = st.sidebar.selectbox(
        "Real-Joint Preset",
        options=preset_names,
        key="preset_selector_ui",
        on_change=_on_preset_select,
        help="Loads standard ASTM/AWS joint compositions automatically; all fields remain editable.",
    )

    st.sidebar.caption(PRESETS[selected_preset]["description"])

    # Base 1, Base 2, Filler selectors
    b1_choice = st.sidebar.selectbox("Base Metal 1", options=base_options, key="base1_choice")
    b2_choice = st.sidebar.selectbox("Base Metal 2", options=base_options, key="base2_choice")
    fl_choice = st.sidebar.selectbox("Filler Metal", options=filler_options, key="filler_choice")

    # Dilution slider + numeric input (numeric allows out-of-range test entry)
    st.sidebar.markdown("**Base-Metal Dilution (`%`)**")
    st.sidebar.caption("Typical arc-welding band: **20% – 40%**")
    d_col1, d_col2 = st.sidebar.columns([2, 1])
    d_col1.slider(
        "Dilution slider (%)",
        min_value=0.0,
        max_value=100.0,
        step=1.0,
        key="dilution_slider",
        on_change=_sync_from_slider,
        label_visibility="collapsed",
    )
    dilution_pct_input = d_col2.number_input(
        "Dilution (%)",
        step=1.0,
        format="%.1f",
        key="dilution_num",
        on_change=_sync_from_num,
        label_visibility="collapsed",
        help="Valid range: 0.0% to 100.0%. Out-of-range values trigger a validation error.",
    )

    process_choice = st.sidebar.selectbox(
        "Welding Process",
        options=PROCESS_OPTIONS,
        key="process_choice",
        help="Selecting Laser / Electron Beam triggers a rapid-cooling applicability warning.",
    )

    # Adjustable metallurgical thresholds & assumed N override
    with st.sidebar.expander("Metallurgical Thresholds & Assumed N", expanded=False):
        st.caption("Default FN limits follow Lippold & Kotecki (2005).")
        fn_min = st.number_input("Minimum Safe FN (hot-cracking limit, FN)", value=3.0, min_value=0.0, max_value=99.0, step=0.5)
        fn_max = st.number_input("Maximum Safe FN (toughness / sigma limit, FN)", value=12.0, min_value=0.5, max_value=100.0, step=0.5)
        use_custom_n = st.checkbox(
            "Override assumed N when blank",
            value=False,
            help=(
                f"By default, blank N assumes {ASSUMED_N_FILLER_WT:.2f} wt% for stainless fillers, "
                f"{ASSUMED_N_BASE_SS_WT:.2f} wt% for stainless base metals, and 0.00 wt% for carbon steel."
            ),
        )
        assumed_n_override: Optional[float] = None
        if use_custom_n:
            assumed_n_override = st.number_input(
                "Assumed N for blank fields (wt%)",
                value=0.04,
                min_value=0.0,
                max_value=0.50,
                step=0.005,
                format="%.3f",
            )

    # Quick one-click preset buttons on main page (Requirement #7)
    st.markdown("**Quick-Load Real-Joint Presets:**")
    pcols = st.columns(3)
    for col, pname in zip(pcols, preset_names[:3]):
        col.button(
            pname,
            key=f"btn_{pname}",
            on_click=_apply_preset,
            args=(pname,),
            width="stretch",
        )

    # Prominent process warning banner if rapid-cooling process chosen
    proc_warn = check_process_applicability(process_choice)
    if proc_warn:
        st.error(f"**{proc_warn}**")

    # Resolve & validate inputs
    b1_name, b1_raw, b1_allow_blank = _resolve_alloy_input(
        "Base 1", b1_choice, alloy_map, "base", assumed_n_override, "Base1"
    )
    b2_name, b2_raw, b2_allow_blank = _resolve_alloy_input(
        "Base 2", b2_choice, alloy_map, "base", assumed_n_override, "Base2"
    )
    fl_name, fl_raw, fl_allow_blank = _resolve_alloy_input(
        "Filler", fl_choice, alloy_map, "filler", assumed_n_override, "Filler"
    )

    v_b1 = validate_composition(b1_raw, label=f"Base 1 ({b1_choice})", alloy_type="base", assumed_n_override=assumed_n_override, allow_blank_as_zero=b1_allow_blank)
    v_b2 = validate_composition(b2_raw, label=f"Base 2 ({b2_choice})", alloy_type="base", assumed_n_override=assumed_n_override, allow_blank_as_zero=b2_allow_blank)
    v_fl = validate_composition(fl_raw, label=f"Filler ({fl_choice})", alloy_type="filler", assumed_n_override=assumed_n_override, allow_blank_as_zero=fl_allow_blank)
    d_valid, d_frac, d_errors, d_warnings = validate_dilution(dilution_pct_input)
    t_valid, t_errors = validate_thresholds(fn_min, fn_max)

    all_errors = v_b1.errors + v_b2.errors + v_fl.errors + d_errors + t_errors
    all_warnings = v_b1.warnings + v_b2.warnings + v_fl.warnings + d_warnings
    all_assumptions = v_b1.assumptions + v_b2.assumptions + v_fl.assumptions

    if all_errors:
        st.error("**Input Validation Error — Calculation Halted:**\n\n" + "\n".join(f"- {e}" for e in all_errors))
        st.info("Correct the highlighted input(s) in the sidebar to resume calculations.")
        _render_footer()
        return

    for w in all_warnings:
        st.warning(w)

    # -----------------------------------------------------------------------
    # Core Metallurgical Calculations
    # -----------------------------------------------------------------------
    b1_comp = v_b1.composition
    b2_comp = v_b2.composition
    fl_comp = v_fl.composition
    avg_base = average_base_composition(b1_comp, b2_comp)
    assert d_frac is not None
    weld_comp = mix_weld_composition(b1_comp, b2_comp, fl_comp, d_frac)
    dilution_pct = d_frac * 100.0

    b1_s = schaeffler_equivalents(b1_comp)
    b2_s = schaeffler_equivalents(b2_comp)
    avg_s = schaeffler_equivalents(avg_base)
    fl_s = schaeffler_equivalents(fl_comp)
    weld_s = schaeffler_equivalents(weld_comp)

    b1_w = wrc1992_equivalents(b1_comp)
    b2_w = wrc1992_equivalents(b2_comp)
    avg_w = wrc1992_equivalents(avg_base)
    fl_w = wrc1992_equivalents(fl_comp)
    weld_w = wrc1992_equivalents(weld_comp)

    weld_region = classifier.classify_schaeffler(*weld_s)
    wrc_res = classifier.predict_wrc1992(*weld_w)
    sweep_res = compute_dilution_sweep(b1_comp, b2_comp, fl_comp, classifier, fn_min=fn_min, fn_max=fn_max, step_pct=0.5)
    risk = evaluate_risks(
        region=weld_region,
        fn_pred=wrc_res["fn"],
        solidification_mode=wrc_res["mode"],
        wrc_in_bounds=wrc_res["in_bounds"],
        creq_wrc=weld_w[0],
        nieq_wrc=weld_w[1],
        weld_comp=weld_comp,
        fn_min=fn_min,
        fn_max=fn_max,
        process=process_choice,
    )

    # Build dictionary of standard AWS A5.9 filler candidates for comparison table
    std_fillers: Dict[str, Dict[str, float]] = {}
    for _, frow in filler_rows.iterrows():
        fid = str(frow["alloy_id"])
        vf = validate_composition(
            row_to_raw_composition(frow),
            label=fid,
            alloy_type="filler",
            assumed_n_override=assumed_n_override,
            allow_blank_as_zero=True,
        )
        std_fillers[fid] = vf.composition

    rec_res = compare_and_recommend_fillers(
        base1=b1_comp,
        base2=b2_comp,
        dilution_percent=dilution_pct,
        fillers=std_fillers,
        classifier=classifier,
        fn_min=fn_min,
        fn_max=fn_max,
        base1_name=b1_choice,
        base2_name=b2_choice,
        process=process_choice,
    )

    eq_table = pd.DataFrame(
        [
            {"Material": f"Base 1 ({b1_choice})", "Schaeffler Cr_eq (wt% eq.)": round(b1_s[0], 2), "Schaeffler Ni_eq (wt% eq.)": round(b1_s[1], 2), "WRC-1992 Cr_eq (wt% eq.)": round(b1_w[0], 2), "WRC-1992 Ni_eq (wt% eq.)": round(b1_w[1], 2)},
            {"Material": f"Base 2 ({b2_choice})", "Schaeffler Cr_eq (wt% eq.)": round(b2_s[0], 2), "Schaeffler Ni_eq (wt% eq.)": round(b2_s[1], 2), "WRC-1992 Cr_eq (wt% eq.)": round(b2_w[0], 2), "WRC-1992 Ni_eq (wt% eq.)": round(b2_w[1], 2)},
            {"Material": f"Filler ({fl_choice})", "Schaeffler Cr_eq (wt% eq.)": round(fl_s[0], 2), "Schaeffler Ni_eq (wt% eq.)": round(fl_s[1], 2), "WRC-1992 Cr_eq (wt% eq.)": round(fl_w[0], 2), "WRC-1992 Ni_eq (wt% eq.)": round(fl_w[1], 2)},
            {"Material": f"Weld Metal ({dilution_pct:.1f}% D)", "Schaeffler Cr_eq (wt% eq.)": round(weld_s[0], 2), "Schaeffler Ni_eq (wt% eq.)": round(weld_s[1], 2), "WRC-1992 Cr_eq (wt% eq.)": round(weld_w[0], 2), "WRC-1992 Ni_eq (wt% eq.)": round(weld_w[1], 2)},
        ]
    )

    # -----------------------------------------------------------------------
    # Top KPI Strip (Status explicitly in words)
    # -----------------------------------------------------------------------
    fn_disp = f"{wrc_res['fn']:.1f} FN" if (wrc_res["in_bounds"] and wrc_res["fn"] is not None) else "Out of bounds"
    # Keep KPI card crisp without truncation while showing full phase name underneath
    if "(" in weld_region and weld_region.endswith(")"):
        reg_full, reg_code = weld_region.rsplit("(", 1)
        reg_short = reg_code[:-1].strip()
        reg_sub = reg_full.strip()
    else:
        reg_short, reg_sub = weld_region, ""
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Schaeffler Region", reg_short, reg_sub if reg_sub else None)
    k2.metric("WRC-1992 Ferrite", fn_disp, f"Mode {wrc_res['mode']}" if wrc_res["in_bounds"] else "Check Schaeffler")
    k3.metric("Dilution", f"{dilution_pct:.1f}%", "In 20–40% band" if 20 <= dilution_pct <= 40 else "Outside 20–40%")
    k4.metric("Recommended Filler", rec_res["recommended_filler"], "Best match" if fl_choice == rec_res["recommended_filler"] else f"Selected: {fl_choice}")
    with k5:
        st.markdown("**Overall Risk Status**")
        st.markdown(_badge_html(risk.overall_status, f"{risk.overall_status}"), unsafe_allow_html=True)

    # -----------------------------------------------------------------------
    # All 7 Required Outputs Organized into Clean Tabs
    # -----------------------------------------------------------------------
    tab_eq, tab_sch, tab_wrc, tab_dil, tab_cmp, tab_risk, tab_dl = st.tabs([
        "1. Equivalents & Chemistry",
        "2. Schaeffler Diagram",
        "3. WRC-1992 Diagram",
        "4. Dilution Explorer",
        "5. Filler Comparison",
        "6. Risk Panel",
        "7. Selection Sheet",
    ])

    # Output 1: Equivalents Card & Weld Composition
    with tab_eq:
        st.subheader("Chromium & Nickel Equivalents (wt% eq.)")
        c_s, c_w = st.columns(2)
        with c_s:
            st.markdown("##### Schaeffler (1949)")
            sc1, sc2 = st.columns(2)
            sc1.metric("Weld Cr_eq (wt% eq.)", f"{weld_s[0]:.2f}")
            sc2.metric("Weld Ni_eq (wt% eq.)", f"{weld_s[1]:.2f}")
            st.latex(r"Cr_{eq} = Cr + Mo + 1.5\,Si + 0.5\,Nb")
            st.latex(r"Ni_{eq} = Ni + 30\,C + 0.5\,Mn")
        with c_w:
            st.markdown("##### WRC-1992 (Kotecki & Siewert, 1992)")
            wc1, wc2 = st.columns(2)
            wc1.metric("Weld Cr_eq (wt% eq.)", f"{weld_w[0]:.2f}")
            wc2.metric("Weld Ni_eq (wt% eq.)", f"{weld_w[1]:.2f}")
            st.latex(r"Cr_{eq} = Cr + Mo + 0.7\,Nb")
            st.latex(r"Ni_{eq} = Ni + 35\,C + 20\,N + 0.25\,Cu")

        st.dataframe(eq_table, hide_index=True, width="stretch")

        st.subheader("Calculated Weld-Metal Chemical Composition (wt%)")
        st.latex(r"\mathrm{Weld}_i = D \cdot \frac{\mathrm{Base1}_i + \mathrm{Base2}_i}{2} + (1 - D) \cdot \mathrm{Filler}_i")
        comp_df = pd.DataFrame(
            [
                {
                    "Element": ELEMENT_LABELS[el],
                    "Base 1 (wt%)": round(b1_comp[el], 4),
                    "Base 2 (wt%)": round(b2_comp[el], 4),
                    "Avg Base (wt%)": round(avg_base[el], 4),
                    "Filler (wt%)": round(fl_comp[el], 4),
                    "Weld Metal (wt%)": round(weld_comp[el], 4),
                }
                for el in ELEMENTS
            ]
        )
        st.dataframe(comp_df, hide_index=True, width="stretch")

        if all_assumptions:
            with st.expander("Nitrogen & Unreported Element Assumptions Applied in Memory", expanded=True):
                for note in all_assumptions:
                    st.markdown(f"- {note}")

    # Output 2: Schaeffler Diagram
    with tab_sch:
        st.subheader("Schaeffler (1949) Constitution Diagram")
        st.markdown(f"**Predicted Weld Microstructure Region:** `{weld_region}`")
        if "Martensite" in weld_region or weld_region in {"Martensite (M)", "Austenite + Martensite (A+M)", "Martensite + Ferrite (M+F)", "Austenite + Martensite + Ferrite (A+M+F)"}:
            st.markdown(_badge_html("DANGER", f"DANGER: MARTENSITE RISK — {weld_region}"), unsafe_allow_html=True)
        else:
            st.markdown(_badge_html("SAFE", f"NO MARTENSITE — {weld_region}"), unsafe_allow_html=True)

        fig_sch = plot_schaeffler_plotly(
            classifier=classifier,
            base1_pt=b1_s,
            base2_pt=b2_s,
            avg_base_pt=avg_s,
            filler_pt=fl_s,
            weld_pt=weld_s,
            base1_label=b1_choice,
            base2_label=b2_choice,
            filler_label=fl_choice,
            dilution_pct=dilution_pct,
            weld_region=weld_region,
        )
        st.plotly_chart(fig_sch, theme=None, width="stretch")
        st.caption("Caption: Adapted from Schaeffler (1949), *Metal Progress*, 56(11), 680–680B. Programmatically redrawn from digitized polygon vertices.")

    # Output 3: WRC-1992 Diagram
    with tab_wrc:
        st.subheader("WRC-1992 Constitution Diagram")
        wc_a, wc_b, wc_c = st.columns(3)
        wc_a.metric("Predicted Ferrite Number", fn_disp)
        wc_b.metric("Solidification Mode", f"Mode {wrc_res['mode']}" if wrc_res["in_bounds"] else "Outside bounds")
        wc_c.metric("Cr_eq / Ni_eq Ratio (dimensionless)", f"{wrc_res['ratio']:.2f}")

        if not wrc_res["in_bounds"]:
            st.warning(wrc_res["note"])
        elif wrc_res.get("capped"):
            st.info(wrc_res["note"])
        else:
            st.caption(wrc_res["note"])

        fig_wrc = plot_wrc1992_plotly(
            classifier=classifier,
            base1_pt=b1_w,
            base2_pt=b2_w,
            avg_base_pt=avg_w,
            filler_pt=fl_w,
            weld_pt=weld_w,
            base1_label=b1_choice,
            base2_label=b2_choice,
            filler_label=fl_choice,
            dilution_pct=dilution_pct,
            wrc_result=wrc_res,
        )
        st.plotly_chart(fig_wrc, theme=None, width="stretch")
        st.caption("Caption: Adapted from Kotecki & Siewert (1992), *Welding Journal*, 71(5), 171s–178s. Programmatically redrawn from digitized iso-FN and solidification boundary coordinates.")

    # Output 4: Dilution Explorer
    with tab_dil:
        st.subheader("Dilution Explorer & Safe Dilution Window")
        if sweep_res["safe_intervals"]:
            st.success(f"**{sweep_res['safe_window_text']}**")
        else:
            st.error(f"**{sweep_res['safe_window_text']}** (target: {fn_min:.1f}–{fn_max:.1f} FN, no martensite).")

        if sweep_res["martensite_onset_pct"] is not None:
            st.warning(
                f"Martensite-containing Schaeffler region begins at **{sweep_res['martensite_onset_pct']:.1f}% dilution** "
                f"with `{fl_choice}`."
            )
        else:
            st.info(f"`{fl_choice}` avoids martensite across the full 0%–100% dilution sweep.")

        fig_dil = plot_dilution_plotly(
            sweep_result=sweep_res,
            current_dilution_pct=dilution_pct,
            fn_min=fn_min,
            fn_max=fn_max,
            filler_label=fl_choice,
        )
        st.plotly_chart(fig_dil, theme=None, width="stretch")
        with st.expander("View Dilution Sweep Table (0%–100% in 5% steps)"):
            disp_sw = sweep_res["sweep_df"][sweep_res["sweep_df"]["dilution_pct"] % 5 == 0].copy()
            disp_sw["fn_pred"] = disp_sw["fn_pred"].apply(lambda v: f"{v:.1f} FN" if pd.notna(v) else "Out of bounds")
            disp_sw["is_safe"] = disp_sw["is_safe"].apply(lambda ok: "SAFE" if ok else "OUTSIDE SAFE WINDOW")
            disp_sw = disp_sw.rename(columns={
                "dilution_pct": "Dilution (%)",
                "region": "Schaeffler Region",
                "fn_pred": "WRC-1992 FN",
                "mode": "Mode",
                "is_safe": "Status",
            })[["Dilution (%)", "Schaeffler Region", "WRC-1992 FN", "Mode", "Status"]]
            st.dataframe(disp_sw, hide_index=True, width="stretch")

    # Output 5: Filler Comparison Table
    with tab_cmp:
        st.subheader("AWS A5.9 Standard Filler Comparison")
        st.markdown(
            f"**Joint:** `{b1_choice}` + `{b2_choice}` at **{dilution_pct:.1f}% dilution** "
            f"(Safe band: **{fn_min:.1f}–{fn_max:.1f} FN**, no martensite)"
        )
        st.success(rec_res["justification"])

        def _highlight_rec(row: pd.Series) -> List[str]:
            if row["Recommendation Verdict"] == "RECOMMENDED":
                return ["background-color: #dcfce7; color: #0f172a; font-weight: 600"] * len(row)
            if row["Recommendation Verdict"] == "NOT RECOMMENDED":
                return ["background-color: #fee2e2; color: #0f172a"] * len(row)
            if "AVOID" in str(row["Recommendation Verdict"]):
                return ["background-color: #fef3c7; color: #0f172a"] * len(row)
            return [""] * len(row)

        styled = rec_res["comparison_df"].style.apply(_highlight_rec, axis=1)
        st.dataframe(styled, hide_index=True, width="stretch")
        st.caption("Accessibility note: Recommendations and risks are stated explicitly in words inside the table — colour highlighting is supplementary only.")

    # Output 6: Risk Panel (In Words)
    with tab_risk:
        st.subheader("Metallurgical Risk Assessment (Explicit Text Ratings)")
        st.markdown(f"**Overall Joint Status:** {_badge_html(risk.overall_status)}", unsafe_allow_html=True)
        if risk.process_warning:
            st.error(risk.process_warning)

        rcols = st.columns(2)
        for idx, item in enumerate(risk.items):
            with rcols[idx % 2]:
                st.markdown(
                    f"""
                    <div class="risk-card">
                      <div style="font-weight:700;font-size:1.0rem;color:#0f172a;margin-bottom:6px;">{item.hazard}</div>
                      <div style="margin-bottom:8px;">{_badge_html(item.status, item.headline)}</div>
                      <div style="font-size:0.90rem;color:#334155;">{item.explanation}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    # Output 7: Downloadable Filler Selection Sheet
    with tab_dl:
        st.subheader("Downloadable Filler Selection Sheet")
        st.write(
            "Export a complete engineering record including joint inputs, process, dilution, weld composition, "
            "Schaeffler & WRC-1992 equivalents, FN prediction, safe dilution window, filler comparison, "
            "all four risk assessments, limitations, and citations."
        )

        common_kwargs = dict(
            base1_name=b1_name,
            base2_name=b2_name,
            filler_name=fl_name,
            process=process_choice,
            dilution_pct=dilution_pct,
            fn_min=fn_min,
            fn_max=fn_max,
            weld_comp=weld_comp,
            eq_table=eq_table,
            weld_region=weld_region,
            wrc_res=wrc_res,
            safe_window_text=sweep_res["safe_window_text"],
            comparison_df=rec_res["comparison_df"],
            recommended_filler=rec_res["recommended_filler"],
            justification=rec_res["justification"],
            risk=risk,
            assumptions=all_assumptions,
        )

        pdf_bytes = generate_pdf_report(**common_kwargs)
        html_str = generate_html_report(**common_kwargs)
        md_str = generate_markdown_report(**common_kwargs)
        csv_str = generate_csv_summary(
            base1_name=b1_name,
            base2_name=b2_name,
            filler_name=fl_name,
            process=process_choice,
            dilution_pct=dilution_pct,
            weld_comp=weld_comp,
            eq_table=eq_table,
            comparison_df=rec_res["comparison_df"],
            weld_region=weld_region,
            wrc_res=wrc_res,
            safe_window_text=sweep_res["safe_window_text"],
            recommended_filler=rec_res["recommended_filler"],
        )

        slug = f"{b1_choice}_{b2_choice}_{fl_choice}".replace(" ", "_")
        d1, d2, d3, d4 = st.columns(4)
        d1.download_button("Download PDF Report", data=pdf_bytes, file_name=f"filler_sheet_{slug}.pdf", mime="application/pdf", width="stretch")
        d2.download_button("Download HTML (Print-PDF)", data=html_str, file_name=f"filler_sheet_{slug}.html", mime="text/html", width="stretch")
        d3.download_button("Download Markdown", data=md_str, file_name=f"filler_sheet_{slug}.md", mime="text/markdown", width="stretch")
        d4.download_button("Download CSV Summary", data=csv_str, file_name=f"filler_sheet_{slug}.csv", mime="text/csv", width="stretch")

        with st.expander("Preview Markdown Selection Sheet"):
            st.markdown(md_str)

    _render_footer()


def _render_footer() -> None:
    cites = "<br>".join(f"[{i}] {c}" for i, c in enumerate(CITATIONS_LIST, start=1))
    st.markdown(
        f'<div class="footer-cite"><strong>Standards &amp; Literature Citations:</strong><br>{cites}</div>',
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
