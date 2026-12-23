"""Real-joint presets, process applicability options, and downloadable Filler Selection Sheet generators."""

from __future__ import annotations

import datetime as _dt
import html
import io
from typing import Any, Dict, List, Mapping, Optional

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .metallurgy import ELEMENT_SYMBOLS, ELEMENTS, RiskAssessment

PROCESS_OPTIONS: List[str] = [
    "SMAW (MMA)",
    "GTAW (TIG)",
    "GMAW (MIG/MAG)",
    "FCAW",
    "SAW",
    "Laser / Electron Beam (Rapid Cooling)",
]

PRESETS: Dict[str, Dict[str, Any]] = {
    "304 Pipe to Carbon-Steel Flange": {
        "base1": "SS304",
        "base2": "A36",
        "filler": "ER309L",
        "dilution_percent": 30.0,
        "process": "SMAW (MMA)",
        "description": "Classic dissimilar stainless-to-carbon-steel pipe-to-flange joint. ER309L offsets dilution to avoid martensite and low-ferrite cracking.",
    },
    "316L Chemical Tank": {
        "base1": "SS316L",
        "base2": "SS316L",
        "filler": "ER316L",
        "dilution_percent": 30.0,
        "process": "GTAW (TIG)",
        "description": "Matching low-carbon Mo-bearing austenitic joint for corrosion-resistant chemical storage tanks.",
    },
    "304 to 316L Dissimilar Stainless Joint": {
        "base1": "SS304",
        "base2": "SS316L",
        "filler": "ER316L",
        "dilution_percent": 30.0,
        "process": "GMAW (MIG/MAG)",
        "description": "Dissimilar austenitic stainless joint joining 304 and Mo-bearing 316L. ER316L maintains Mo pitting resistance with safe ferrite.",
    },
    "Custom Joint": {
        "base1": "SS304",
        "base2": "SS304",
        "filler": "ER308L",
        "dilution_percent": 30.0,
        "process": "GTAW (TIG)",
        "description": "Freely choose database or custom base-metal and filler compositions (wt%) and explore dilution.",
    },
}

LIMITATIONS_TEXT = (
    "These constitution diagrams apply to standard arc welding processes only (SMAW, GTAW, GMAW, FCAW, SAW) — "
    "NOT to rapid-cooling processes such as laser or electron beam welding. Accuracy depends on actual heat/lot "
    "chemical composition and arc nitrogen pickup; assumed nitrogen values affect predicted FN significantly. "
    "Always verify weld-metal Ferrite Number experimentally using a calibrated magnetic instrument "
    "(e.g., Ferritescope per AWS A4.2M / ISO 8249)."
)

CITATIONS_LIST: List[str] = [
    "Schaeffler, A. L. (1949). Constitution Diagram for Stainless Steel Weld Metal. Metal Progress, 56(11), 680–680B.",
    "DeLong, W. T. (1974). Ferrite in Austenitic Stainless Steel Weld Metal. Welding Journal, 53(7), 273s–286s.",
    "Kotecki, D. J., & Siewert, T. A. (1992). WRC-1992 Constitution Diagram for Stainless Steel Weld Metals: A Modification of the WRC-1988 Diagram. Welding Journal, 71(5), 171s–178s.",
    "Lippold, J. C., & Kotecki, D. J. (2005). Welding Metallurgy and Weldability of Stainless Steels. John Wiley & Sons (ISBN 978-0-471-47379-4).",
    "ASTM A240/A240M — Chromium and Chromium-Nickel Stainless Steel Plate, Sheet, and Strip; ASTM A36/A36M — Carbon Structural Steel; AWS A5.9/A5.9M — Bare Stainless Steel Welding Electrodes and Rods; AWS A4.2M / ISO 8249.",
]


def _fmt_fn(wrc_res: Mapping[str, Any]) -> str:
    if wrc_res.get("in_bounds") and wrc_res.get("fn") is not None:
        return f"{wrc_res['fn']:.1f} FN"
    return "Outside WRC-1992 bounds"


def _df_to_markdown(df: pd.DataFrame) -> str:
    cols = [str(c) for c in df.columns]
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join(["---"] * len(cols)) + " |"
    body = [
        "| " + " | ".join(str(v).replace("|", "\\|") for v in row) + " |"
        for row in df.itertuples(index=False, name=None)
    ]
    return "\n".join([header, sep, *body])


def generate_markdown_report(
    base1_name: str,
    base2_name: str,
    filler_name: str,
    process: str,
    dilution_pct: float,
    fn_min: float,
    fn_max: float,
    weld_comp: Mapping[str, float],
    eq_table: pd.DataFrame,
    weld_region: str,
    wrc_res: Mapping[str, Any],
    safe_window_text: str,
    comparison_df: pd.DataFrame,
    recommended_filler: str,
    justification: str,
    risk: RiskAssessment,
    assumptions: List[str],
) -> str:
    """Generate clean Markdown Filler Selection Sheet."""
    today = _dt.date.today().isoformat()
    lines: List[str] = [
        "# Stainless Steel Filler Selection Sheet",
        "",
        f"- **Date:** {today}",
        f"- **Course / Group:** MME-429(L) Materials Engineering Lab-VI — Group 4",
        f"- **Joint:** {base1_name} + {base2_name}",
        f"- **Selected Filler:** {filler_name}",
        f"- **Recommended Filler:** {recommended_filler}",
        f"- **Welding Process:** {process}",
        f"- **Dilution:** {dilution_pct:.1f}% (typical arc-welding band: 20–40%)",
        f"- **Configured Safe FN Limits:** {fn_min:.1f} – {fn_max:.1f} FN",
        f"- **Schaeffler Region:** {weld_region}",
        f"- **WRC-1992 Prediction:** {_fmt_fn(wrc_res)} (Mode {wrc_res.get('mode', 'N/A')})",
        f"- **Safe Dilution Window ({filler_name}):** {safe_window_text}",
        "",
    ]

    if risk.process_warning:
        lines += [f"> **WARNING:** {risk.process_warning}", ""]

    lines += ["## 1. Equivalents Summary", "", _df_to_markdown(eq_table), ""]
    lines += ["## 2. Calculated Weld-Metal Composition (wt%)", ""]
    lines += ["| Element | Weld Metal (wt%) |", "| --- | ---: |"]
    for el in ELEMENTS:
        lines.append(f"| {ELEMENT_SYMBOLS[el]} | {weld_comp[el]:.4f} |")
    lines.append("")

    if assumptions:
        lines += ["### Assumed / Imputed Inputs", ""]
        for a in assumptions:
            lines.append(f"- {a}")
        lines.append("")

    lines += ["## 3. Filler Comparison Table", "", _df_to_markdown(comparison_df), ""]
    lines += ["**Engineering Justification:** " + justification.replace("**", "").replace("`", ""), ""]

    lines += [f"## 4. Metallurgical Risk Assessment (Overall: {risk.overall_status})", ""]
    for item in risk.items:
        label = item.headline if item.status in item.headline else f"{item.status} ({item.headline})"
        lines.append(f"- **{item.hazard} — {label}:** {item.explanation}")
    lines.append("")

    lines += ["## 5. Limitations", "", LIMITATIONS_TEXT, ""]
    lines += ["## 6. References", ""]
    for c in CITATIONS_LIST:
        lines.append(f"- {c}")
    return "\n".join(lines) + "\n"


def generate_csv_summary(
    base1_name: str,
    base2_name: str,
    filler_name: str,
    process: str,
    dilution_pct: float,
    weld_comp: Mapping[str, float],
    eq_table: pd.DataFrame,
    comparison_df: pd.DataFrame,
    weld_region: str,
    wrc_res: Mapping[str, Any],
    safe_window_text: str,
    recommended_filler: str,
) -> str:
    """Export tidy CSV summary containing joint metadata, weld composition, equivalents, and filler table."""
    rows: List[Dict[str, Any]] = [
        {"section": "meta", "parameter": "date", "value": _dt.date.today().isoformat(), "unit": "ISO-8601"},
        {"section": "meta", "parameter": "base1", "value": base1_name, "unit": "-"},
        {"section": "meta", "parameter": "base2", "value": base2_name, "unit": "-"},
        {"section": "meta", "parameter": "selected_filler", "value": filler_name, "unit": "-"},
        {"section": "meta", "parameter": "recommended_filler", "value": recommended_filler, "unit": "-"},
        {"section": "meta", "parameter": "process", "value": process, "unit": "-"},
        {"section": "meta", "parameter": "dilution", "value": round(dilution_pct, 2), "unit": "%"},
        {"section": "result", "parameter": "schaeffler_region", "value": weld_region, "unit": "-"},
        {"section": "result", "parameter": "wrc1992_fn", "value": _fmt_fn(wrc_res), "unit": "FN"},
        {"section": "result", "parameter": "solidification_mode", "value": wrc_res.get("mode", "N/A"), "unit": "-"},
        {"section": "result", "parameter": "safe_dilution_window", "value": safe_window_text, "unit": "%"},
    ]
    for el in ELEMENTS:
        rows.append({"section": "weld_composition", "parameter": ELEMENT_SYMBOLS[el], "value": round(weld_comp[el], 5), "unit": "wt%"})
    for _, r in eq_table.iterrows():
        for col in eq_table.columns[1:]:
            rows.append({"section": "equivalents", "parameter": f"{r.iloc[0]} | {col}", "value": r[col], "unit": "wt% eq."})
    for _, r in comparison_df.iterrows():
        rows.append(
            {
                "section": f"filler_compare_{r['Filler']}",
                "parameter": f"{r['Schaeffler Region']} | {r['WRC-1992 FN']} | Mode {r['Solidification Mode']} | Window {r['Safe Dilution Window (%)']}",
                "value": f"{r['Risk Status (in words)']} -> {r['Recommendation Verdict']}",
                "unit": "-",
            }
        )
    return pd.DataFrame(rows).to_csv(index=False)


def generate_html_report(
    base1_name: str,
    base2_name: str,
    filler_name: str,
    process: str,
    dilution_pct: float,
    fn_min: float,
    fn_max: float,
    weld_comp: Mapping[str, float],
    eq_table: pd.DataFrame,
    weld_region: str,
    wrc_res: Mapping[str, Any],
    safe_window_text: str,
    comparison_df: pd.DataFrame,
    recommended_filler: str,
    justification: str,
    risk: RiskAssessment,
    assumptions: List[str],
) -> str:
    """Standalone print-to-PDF HTML Filler Selection Sheet."""
    e = html.escape
    today = _dt.date.today().isoformat()
    proc_block = (
        f'<div class="warn-box"><strong>APPLICABILITY WARNING:</strong> {e(risk.process_warning)}</div>'
        if risk.process_warning
        else ""
    )
    assump_html = (
        "<ul>" + "".join(f"<li>{e(a)}</li>" for a in assumptions) + "</ul>"
        if assumptions
        else "<p>All elemental inputs were supplied directly without imputation.</p>"
    )
    risk_rows = "".join(
        f"<tr><td><strong>{e(it.hazard)}</strong></td>"
        f"<td><strong>{e(it.status)}</strong> — {e(it.headline)}</td>"
        f"<td>{e(it.explanation)}</td></tr>"
        for it in risk.items
    )
    comp_rows = "".join(
        f"<tr><td>{ELEMENT_SYMBOLS[el]}</td><td style='text-align:right'>{weld_comp[el]:.4f} wt%</td></tr>"
        for el in ELEMENTS
    )
    clean_just = e(justification.replace("**", "").replace("`", ""))
    cites_html = "".join(f"<li>{e(c)}</li>" for c in CITATIONS_LIST)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Filler Selection Sheet — {e(base1_name)} + {e(base2_name)}</title>
<style>
  body {{ font-family: Arial, Helvetica, sans-serif; color: #0f172a; margin: 28px; line-height: 1.4; font-size: 11pt; }}
  h1 {{ font-size: 18pt; margin-bottom: 4px; color: #0f172a; border-bottom: 3px solid #1d4ed8; padding-bottom: 6px; }}
  h2 {{ font-size: 13pt; margin-top: 20px; color: #1e3a8a; border-bottom: 1px solid #cbd5e1; padding-bottom: 3px; }}
  .meta-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px 18px; background: #f8fafc; padding: 12px 16px; border: 1px solid #cbd5e1; border-radius: 6px; margin-top: 12px; }}
  .warn-box {{ background: #fef3c7; border-left: 4px solid #b45309; padding: 10px 14px; margin: 12px 0; }}
  .limit-box {{ background: #f1f5f9; border-left: 4px solid #334155; padding: 10px 14px; margin: 12px 0; font-size: 10pt; }}
  table {{ border-collapse: collapse; width: 100%; margin: 8px 0; font-size: 9.5pt; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 6px 8px; text-align: left; vertical-align: top; }}
  th {{ background: #e2e8f0; color: #0f172a; }}
  .verdict {{ background: #dcfce7; border: 1px solid #16a34a; padding: 10px 14px; border-radius: 6px; margin: 10px 0; }}
  @media print {{ body {{ margin: 12mm; }} }}
</style>
</head>
<body>
  <h1>Stainless Steel Filler Selection Sheet</h1>
  <p style="margin:0;color:#475569;">MME-429(L) Materials Engineering Lab-VI &bull; Group 4 &bull; Generated {today}</p>

  <div class="meta-grid">
    <div><strong>Base Metal 1:</strong> {e(base1_name)}</div>
    <div><strong>Base Metal 2:</strong> {e(base2_name)}</div>
    <div><strong>Selected Filler:</strong> {e(filler_name)}</div>
    <div><strong>Recommended Filler:</strong> {e(recommended_filler)}</div>
    <div><strong>Welding Process:</strong> {e(process)}</div>
    <div><strong>Dilution:</strong> {dilution_pct:.1f}% (typical 20–40%)</div>
    <div><strong>Schaeffler Region:</strong> {e(weld_region)}</div>
    <div><strong>WRC-1992 Prediction:</strong> {e(_fmt_fn(wrc_res))} (Mode {e(str(wrc_res.get('mode', 'N/A')))})</div>
    <div><strong>Safe FN Band:</strong> {fn_min:.1f} – {fn_max:.1f} FN</div>
    <div><strong>Overall Risk Status:</strong> {e(risk.overall_status)}</div>
  </div>

  {proc_block}
  <div class="verdict"><strong>Safe Dilution Window ({e(filler_name)}):</strong> {e(safe_window_text)}<br>{clean_just}</div>

  <h2>1. Equivalents Summary (Schaeffler &amp; WRC-1992)</h2>
  {eq_table.to_html(index=False, border=0)}

  <h2>2. Calculated Weld-Metal Composition (wt%)</h2>
  <table style="width:55%;"><thead><tr><th>Element</th><th style="text-align:right">Weld Metal</th></tr></thead><tbody>{comp_rows}</tbody></table>
  <h3>Assumed / Imputed Inputs</h3>
  {assump_html}

  <h2>3. Filler Comparison (AWS A5.9 Standard Candidates)</h2>
  {comparison_df.to_html(index=False, border=0)}

  <h2>4. Metallurgical Risk Assessment (In Words)</h2>
  <table><thead><tr><th>Failure Mode</th><th>Status</th><th>Engineering Explanation</th></tr></thead><tbody>{risk_rows}</tbody></table>

  <h2>5. Limitations &amp; Mandatory Verification</h2>
  <div class="limit-box">{e(LIMITATIONS_TEXT)}</div>

  <h2>6. References</h2>
  <ul>{cites_html}</ul>
</body>
</html>
"""


def generate_pdf_report(
    base1_name: str,
    base2_name: str,
    filler_name: str,
    process: str,
    dilution_pct: float,
    fn_min: float,
    fn_max: float,
    weld_comp: Mapping[str, float],
    eq_table: pd.DataFrame,
    weld_region: str,
    wrc_res: Mapping[str, Any],
    safe_window_text: str,
    comparison_df: pd.DataFrame,
    recommended_filler: str,
    justification: str,
    risk: RiskAssessment,
    assumptions: List[str],
) -> bytes:
    """Generate a downloadable PDF Filler Selection Sheet using ReportLab."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.5 * cm, rightMargin=1.5 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm)
    styles = getSampleStyleSheet()
    title_s = ParagraphStyle("TitleS", parent=styles["Heading1"], fontSize=15, textColor=colors.HexColor("#0f172a"), spaceAfter=4)
    h2_s = ParagraphStyle("H2S", parent=styles["Heading2"], fontSize=11, textColor=colors.HexColor("#1e3a8a"), spaceBefore=10, spaceAfter=4)
    body_s = ParagraphStyle("BodyS", parent=styles["BodyText"], fontSize=8.5, leading=11)
    cell_s = ParagraphStyle("CellS", parent=styles["BodyText"], fontSize=7.2, leading=9)

    story: List[Any] = [
        Paragraph("Stainless Steel Filler Selection Sheet", title_s),
        Paragraph(
            f"MME-429(L) Materials Engineering Lab-VI — Group 4 | Date: {_dt.date.today().isoformat()}",
            body_s,
        ),
        Spacer(1, 0.25 * cm),
    ]

    meta_data = [
        [Paragraph(f"<b>Base 1:</b> {html.escape(base1_name)}", cell_s), Paragraph(f"<b>Base 2:</b> {html.escape(base2_name)}", cell_s)],
        [Paragraph(f"<b>Selected Filler:</b> {html.escape(filler_name)}", cell_s), Paragraph(f"<b>Recommended Filler:</b> {html.escape(recommended_filler)}", cell_s)],
        [Paragraph(f"<b>Process:</b> {html.escape(process)}", cell_s), Paragraph(f"<b>Dilution:</b> {dilution_pct:.1f}% (typical 20–40%)", cell_s)],
        [Paragraph(f"<b>Schaeffler Region:</b> {html.escape(weld_region)}", cell_s), Paragraph(f"<b>WRC-1992:</b> {html.escape(_fmt_fn(wrc_res))} (Mode {wrc_res.get('mode', 'N/A')})", cell_s)],
        [Paragraph(f"<b>Safe FN Band:</b> {fn_min:.1f} – {fn_max:.1f} FN", cell_s), Paragraph(f"<b>Overall Risk:</b> {html.escape(risk.overall_status)}", cell_s)],
    ]
    meta_tbl = Table(meta_data, colWidths=[9.0 * cm, 9.0 * cm])
    meta_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story += [meta_tbl, Spacer(1, 0.2 * cm)]

    if risk.process_warning:
        story += [Paragraph(f"<b>WARNING:</b> {html.escape(risk.process_warning)}", body_s), Spacer(1, 0.15 * cm)]

    story += [
        Paragraph(f"<b>Safe Dilution Window ({html.escape(filler_name)}):</b> {html.escape(safe_window_text)}", body_s),
        Paragraph(html.escape(justification.replace("**", "").replace("`", "")), body_s),
    ]

    # Equivalents table
    story.append(Paragraph("1. Equivalents Summary", h2_s))
    eq_rows = [[Paragraph(f"<b>{html.escape(str(c))}</b>", cell_s) for c in eq_table.columns]]
    for _, r in eq_table.iterrows():
        eq_rows.append([Paragraph(html.escape(str(v)), cell_s) for v in r.tolist()])
    eq_tbl = Table(eq_rows, colWidths=[3.6 * cm] * len(eq_table.columns))
    eq_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(eq_tbl)

    # Weld composition
    story.append(Paragraph("2. Weld-Metal Composition (wt%)", h2_s))
    c_header = [Paragraph(f"<b>{ELEMENT_SYMBOLS[el]}</b>", cell_s) for el in ELEMENTS]
    c_vals = [Paragraph(f"{weld_comp[el]:.3f}", cell_s) for el in ELEMENTS]
    c_tbl = Table([c_header, c_vals], colWidths=[2.0 * cm] * len(ELEMENTS))
    c_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
    ]))
    story.append(c_tbl)
    if assumptions:
        story.append(Paragraph("<b>Assumptions:</b> " + html.escape(" | ".join(assumptions)), cell_s))

    # Filler comparison
    story.append(Paragraph("3. Filler Comparison", h2_s))
    fc_rows = [[Paragraph(f"<b>{html.escape(str(c))}</b>", cell_s) for c in comparison_df.columns]]
    for _, r in comparison_df.iterrows():
        fc_rows.append([Paragraph(html.escape(str(v)), cell_s) for v in r.tolist()])
    fc_tbl = Table(fc_rows, colWidths=[1.6 * cm, 3.0 * cm, 2.0 * cm, 1.8 * cm, 2.2 * cm, 3.8 * cm, 3.6 * cm])
    fc_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(fc_tbl)

    # Risk panel
    story.append(Paragraph("4. Metallurgical Risk Assessment (In Words)", h2_s))
    rk_rows = [[Paragraph("<b>Failure Mode</b>", cell_s), Paragraph("<b>Status</b>", cell_s), Paragraph("<b>Explanation</b>", cell_s)]]
    for it in risk.items:
        rk_rows.append([
            Paragraph(f"<b>{html.escape(it.hazard)}</b>", cell_s),
            Paragraph(f"<b>{html.escape(it.status)}</b>: {html.escape(it.headline)}", cell_s),
            Paragraph(html.escape(it.explanation), cell_s),
        ])
    rk_tbl = Table(rk_rows, colWidths=[3.8 * cm, 5.2 * cm, 9.0 * cm])
    rk_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(rk_tbl)

    # Limitations & References
    story.append(Paragraph("5. Limitations &amp; Mandatory Verification", h2_s))
    story.append(Paragraph(html.escape(LIMITATIONS_TEXT), body_s))
    story.append(Paragraph("6. References", h2_s))
    for c in CITATIONS_LIST:
        story.append(Paragraph(f"• {html.escape(c)}", cell_s))

    doc.build(story)
    return buf.getvalue()
