"""Schaeffler (1949) and WRC-1992 (Kotecki & Siewert, 1992) diagram lookup, interpolation, and plotting.

All diagrams are drawn strictly from project CSV coordinate tables (no copyrighted raster images).
Color palettes are colorblind-accessible, and every phase field/zone is labeled directly in text.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple

import matplotlib.figure
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from matplotlib.path import Path as MplPath
from scipy.interpolate import LinearNDInterpolator

from .metallurgy import resolve_data_path

# Axis domains matching digitized Schaeffler Fig. 1 and WRC-1992 Fig. 6 (Kotecki & Siewert, 1992)
SCHAEFFLER_BOUNDS = (0.0, 40.0, 0.0, 30.0)  # (cr_min, cr_max, ni_min, ni_max)
WRC_BOUNDS = (17.0, 31.0, 9.0, 18.0)  # (cr_min, cr_max, ni_min, ni_max)

# Accessible muted fills + high-contrast label locations for Schaeffler (1949) Fig. 1 regions
SCHAEFFLER_STYLE: Dict[str, Dict[str, Any]] = {
    "Austenite (A)": {"fill": "rgba(66, 133, 244, 0.22)", "mpl_fill": "#cfe2ff", "label": "A\n(Austenite)", "short": "A", "pos": (19.0, 24.5)},
    "Austenite + Ferrite (A+F)": {"fill": "rgba(52, 168, 83, 0.22)", "mpl_fill": "#d1e7dd", "label": "A+F\n(Austenite +\nFerrite)", "short": "A+F", "pos": (30.5, 19.5)},
    "Ferrite (F)": {"fill": "rgba(251, 188, 5, 0.24)", "mpl_fill": "#fff3cd", "label": "F\n(Ferrite)", "short": "F", "pos": (31.5, 3.0)},
    "Martensite (M)": {"fill": "rgba(217, 48, 37, 0.22)", "mpl_fill": "#f8d7da", "label": "M\n(Martensite)", "short": "M", "pos": (6.0, 8.2)},
    "Austenite + Martensite (A+M)": {"fill": "rgba(234, 134, 0, 0.24)", "mpl_fill": "#ffe5d0", "label": "A+M", "short": "A+M", "pos": (8.5, 16.0)},
    "Martensite + Ferrite (M+F)": {"fill": "rgba(147, 52, 230, 0.20)", "mpl_fill": "#e2d9f3", "label": "M+F", "short": "M+F", "pos": (13.4, 2.8)},
    "Austenite + Martensite + Ferrite (A+M+F)": {"fill": "rgba(165, 42, 42, 0.28)", "mpl_fill": "#e8c4c4", "label": "A+M+F", "short": "A+M+F", "pos": (20.2, 6.2)},
}


class DiagramClassifier:
    """Loads Schaeffler polygons and WRC-1992 iso-FN/boundary curves from CSV tables."""

    def __init__(
        self,
        schaeffler_csv: Optional[Path] = None,
        wrc_csv: Optional[Path] = None,
    ) -> None:
        sch_path = (
            Path(schaeffler_csv)
            if schaeffler_csv is not None
            else resolve_data_path("schaeffler_regions.csv", "schaeffler_regions_raw.csv")
        )
        wrc_path = (
            Path(wrc_csv)
            if wrc_csv is not None
            else resolve_data_path("wrc1992_lines.csv", "wrc1992_lines_raw.csv")
        )

        self.schaeffler_df = pd.read_csv(sch_path)
        self.wrc_df = pd.read_csv(wrc_path)

        # Build Schaeffler Path objects
        self.schaeffler_polygons: Dict[str, np.ndarray] = {}
        self.schaeffler_paths: Dict[str, MplPath] = {}
        for region_name, grp in self.schaeffler_df.groupby("region", sort=False):
            verts = grp[["creq", "nieq"]].to_numpy(dtype=float)
            self.schaeffler_polygons[str(region_name)] = verts
            self.schaeffler_paths[str(region_name)] = MplPath(verts)

        # Build WRC-1992 iso-FN interpolator and boundary ratios directly from CSV
        iso_df = self.wrc_df[self.wrc_df["line_type"] == "iso_fn"].copy()
        iso_df["fn_num"] = iso_df["fn_value"].astype(float)
        self.wrc_iso_df = iso_df
        self.wrc_fn_levels: List[float] = sorted(iso_df["fn_num"].unique().tolist())

        pts = iso_df[["creq", "nieq"]].to_numpy(dtype=float)
        vals = iso_df["fn_num"].to_numpy(dtype=float)
        self._wrc_interp = LinearNDInterpolator(pts, vals)

        # Derive exact FN=0 and FN=100 linear equations from CSV points for clean low/high classification
        fn0_pts = iso_df[iso_df["fn_num"] == 0.0][["creq", "nieq"]].to_numpy(dtype=float)
        fn100_pts = iso_df[iso_df["fn_num"] == 100.0][["creq", "nieq"]].to_numpy(dtype=float)
        self._fn0_fit = np.polyfit(fn0_pts[:, 1], fn0_pts[:, 0], 1)  # Cr = m*Ni + c
        self._fn100_fit = np.polyfit(fn100_pts[:, 1], fn100_pts[:, 0], 1)  # Cr = m*Ni + c

        # Solidification mode boundaries from digitized Fig. 6 curves (sorted by Ni_eq)
        bnd_df = self.wrc_df[self.wrc_df["line_type"] == "boundary"].copy()
        self.wrc_boundaries: Dict[str, np.ndarray] = {}
        self.mode_ratios: Dict[str, float] = {}
        for bname, grp in bnd_df.groupby("fn_value", sort=False):
            arr = grp[["creq", "nieq"]].to_numpy(dtype=float)
            arr = arr[np.argsort(arr[:, 1])]
            self.wrc_boundaries[str(bname)] = arr
            self.mode_ratios[str(bname)] = float(np.median(arr[:, 0] / arr[:, 1]))

        # Store top boundary endpoints for exact FN=0 / FN=100 side detection
        self._fn0_sorted = fn0_pts[np.argsort(fn0_pts[:, 1])]
        self._fn100_sorted = fn100_pts[np.argsort(fn100_pts[:, 1])]

    def classify_schaeffler(self, creq: float, nieq: float) -> str:
        """Classify (Cr_eq, Ni_eq) into a Schaeffler phase field via point-in-polygon lookup."""
        cr_lo, cr_hi, ni_lo, ni_hi = SCHAEFFLER_BOUNDS
        if not (cr_lo <= creq <= cr_hi and ni_lo <= nieq <= ni_hi):
            return f"Outside Diagram Bounds (Cr_eq={creq:.2f}, Ni_eq={nieq:.2f})"

        pt = (float(creq), float(nieq))
        # Exact interior test first
        for region_name, path in self.schaeffler_paths.items():
            if path.contains_point(pt):
                return region_name
        # Boundary tolerance pass for points lying precisely on shared edges/vertices
        for region_name, path in self.schaeffler_paths.items():
            if path.contains_point(pt, radius=1e-6):
                return region_name
        return f"Outside Diagram Bounds (Cr_eq={creq:.2f}, Ni_eq={nieq:.2f})"

    def solidification_mode(self, creq: float, nieq: float) -> str:
        """Return WRC-1992 solidification mode (A, AF, FA, or F) against digitized Fig. 6 curves."""
        if nieq <= 0:
            return "F"
        # Compare Cr_eq against interpolated Cr_eq of each digitized boundary at given Ni_eq
        def _bnd_cr(bname: str, fallback_ratio: float) -> float:
            arr = self.wrc_boundaries.get(bname)
            if arr is None or len(arr) < 2:
                return fallback_ratio * nieq
            if nieq < arr[0, 1]:
                # Linear extrapolation below lower end using first segment
                m = (arr[1, 0] - arr[0, 0]) / max(1e-9, arr[1, 1] - arr[0, 1])
                return float(arr[0, 0] + m * (nieq - arr[0, 1]))
            if nieq > arr[-1, 1]:
                m = (arr[-1, 0] - arr[-2, 0]) / max(1e-9, arr[-1, 1] - arr[-2, 1])
                return float(arr[-1, 0] + m * (nieq - arr[-1, 1]))
            return float(np.interp(nieq, arr[:, 1], arr[:, 0]))

        cr_a_af = _bnd_cr("A/AF", self.mode_ratios.get("A/AF", 1.25))
        cr_af_fa = _bnd_cr("AF/FA", self.mode_ratios.get("AF/FA", 1.48))
        cr_fa_f = _bnd_cr("FA/F", self.mode_ratios.get("FA/F", 1.95))

        if creq < cr_a_af:
            return "A"
        if creq < cr_af_fa:
            return "AF"
        if creq < cr_fa_f:
            return "FA"
        return "F"

    def predict_wrc1992(self, creq: float, nieq: float) -> Dict[str, Any]:
        """Interpolate WRC-1992 Ferrite Number (FN) and solidification mode for (Cr_eq, Ni_eq)."""
        cr_lo, cr_hi, ni_lo, ni_hi = WRC_BOUNDS
        mode = self.solidification_mode(creq, nieq)
        ratio = creq / nieq if nieq > 0 else float("inf")

        if not (cr_lo <= creq <= cr_hi and ni_lo <= nieq <= ni_hi):
            return {
                "in_bounds": False,
                "fn": None,
                "mode": mode,
                "ratio": ratio,
                "capped": False,
                "note": (
                    f"Point (Cr_eq = {creq:.2f}, Ni_eq = {nieq:.2f}) lies outside the WRC-1992 "
                    f"diagram axes (Cr_eq {cr_lo:.0f}–{cr_hi:.0f}, Ni_eq {ni_lo:.0f}–{ni_hi:.0f}). "
                    "Use the Schaeffler diagram to assess martensite risk."
                ),
            }

        fn_raw = float(self._wrc_interp(creq, nieq))
        if np.isnan(fn_raw):
            # Inside axes [17,31]x[9,18] but outside convex hull of digitized iso-FN curves (Fig. 6)
            cr_at_fn0 = (
                float(np.interp(nieq, self._fn0_sorted[:, 1], self._fn0_sorted[:, 0]))
                if self._fn0_sorted[0, 1] <= nieq <= self._fn0_sorted[-1, 1]
                else float(np.polyval(self._fn0_fit, nieq))
            )
            cr_at_fn100 = float(np.polyval(self._fn100_fit, nieq))
            if creq <= cr_at_fn0 and nieq >= self._fn0_sorted[0, 1] - 0.5:
                return {
                    "in_bounds": True,
                    "fn": 0.0,
                    "mode": mode,
                    "ratio": ratio,
                    "capped": True,
                    "note": "Left/above the 0 FN boundary (fully austenitic; predicted 0.0 FN).",
                }
            if creq >= cr_at_fn100 and nieq <= self._fn100_sorted[-1, 1] + 0.3:
                return {
                    "in_bounds": True,
                    "fn": 100.0,
                    "mode": mode,
                    "ratio": ratio,
                    "capped": True,
                    "note": "Right/below the 100 FN contour (>100 FN high-ferrite zone; capped at 100.0 FN).",
                }
            return {
                "in_bounds": False,
                "fn": None,
                "mode": mode,
                "ratio": ratio,
                "capped": False,
                "note": (
                    f"Point (Cr_eq = {creq:.2f}, Ni_eq = {nieq:.2f}) falls outside the drawn iso-FN "
                    "envelope of Kotecki & Siewert (1992) Fig. 6; extrapolation is not reliable."
                ),
            }

        fn_val = float(np.clip(fn_raw, 0.0, 100.0))
        return {
            "in_bounds": True,
            "fn": fn_val,
            "mode": mode,
            "ratio": ratio,
            "capped": False,
            "note": f"Interpolated within WRC-1992 iso-FN contours (Cr_eq/Ni_eq = {ratio:.2f}, mode {mode}).",
        }


def _close_poly(verts: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    xs = np.append(verts[:, 0], verts[0, 0])
    ys = np.append(verts[:, 1], verts[0, 1])
    return xs, ys


def plot_schaeffler_plotly(
    classifier: DiagramClassifier,
    base1_pt: Tuple[float, float],
    base2_pt: Tuple[float, float],
    avg_base_pt: Tuple[float, float],
    filler_pt: Tuple[float, float],
    weld_pt: Tuple[float, float],
    base1_label: str = "Base 1",
    base2_label: str = "Base 2",
    filler_label: str = "Filler",
    dilution_pct: float = 30.0,
    weld_region: str = "",
) -> go.Figure:
    """Interactive Plotly Schaeffler (1949) constitution diagram."""
    fig = go.Figure()

    for rname, verts in classifier.schaeffler_polygons.items():
        st = SCHAEFFLER_STYLE.get(rname, {"fill": "rgba(180,180,180,0.2)", "label": rname, "pos": (20, 15)})
        xs, ys = _close_poly(verts)
        fig.add_trace(
            go.Scatter(
                x=xs,
                y=ys,
                fill="toself",
                fillcolor=st["fill"],
                line=dict(color="#334155", width=1.4),
                mode="lines",
                name=rname,
                hoverinfo="text",
                text=rname,
                showlegend=False,
            )
        )
        px, py = st["pos"]
        fig.add_annotation(
            x=px,
            y=py,
            text=st["label"].replace("\n", "<br>"),
            showarrow=False,
            font=dict(size=10, color="#0f172a"),
            bgcolor="rgba(255,255,255,0.55)",
            borderpad=2,
        )

    # Dilution tie-line (Average Base -> Filler)
    fig.add_trace(
        go.Scatter(
            x=[avg_base_pt[0], filler_pt[0]],
            y=[avg_base_pt[1], filler_pt[1]],
            mode="lines",
            line=dict(color="#0f172a", width=2.2, dash="dash"),
            name="Dilution tie-line",
            hoverinfo="skip",
        )
    )

    # Base-to-base helper segment
    fig.add_trace(
        go.Scatter(
            x=[base1_pt[0], base2_pt[0]],
            y=[base1_pt[1], base2_pt[1]],
            mode="lines",
            line=dict(color="#64748b", width=1.2, dash="dot"),
            name="Base 1–Base 2 mix line",
            hoverinfo="skip",
        )
    )

    # Key points
    fig.add_trace(
        go.Scatter(
            x=[base1_pt[0]],
            y=[base1_pt[1]],
            mode="markers+text",
            marker=dict(size=10, color="#0072B2", symbol="square", line=dict(color="white", width=1)),
            text=[base1_label],
            textposition="top center",
            textfont=dict(color="#0f172a", size=10.5),
            name=f"Base 1: {base1_label}",
            hovertemplate=f"Base 1 ({base1_label})<br>Cr_eq: %{{x:.2f}}<br>Ni_eq: %{{y:.2f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[base2_pt[0]],
            y=[base2_pt[1]],
            mode="markers+text",
            marker=dict(size=10, color="#009E73", symbol="triangle-up", line=dict(color="white", width=1)),
            text=[base2_label],
            textposition="top center",
            textfont=dict(color="#0f172a", size=10.5),
            name=f"Base 2: {base2_label}",
            hovertemplate=f"Base 2 ({base2_label})<br>Cr_eq: %{{x:.2f}}<br>Ni_eq: %{{y:.2f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[avg_base_pt[0]],
            y=[avg_base_pt[1]],
            mode="markers",
            marker=dict(size=9, color="#334155", symbol="diamond", line=dict(color="white", width=1)),
            name="Average Base (50/50)",
            hovertemplate="Average Base (50/50)<br>Cr_eq: %{x:.2f}<br>Ni_eq: %{y:.2f}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[filler_pt[0]],
            y=[filler_pt[1]],
            mode="markers+text",
            marker=dict(size=11, color="#CC79A7", symbol="hexagon", line=dict(color="white", width=1)),
            text=[filler_label],
            textposition="top right",
            textfont=dict(color="#0f172a", size=10.5),
            name=f"Filler: {filler_label}",
            hovertemplate=f"Filler ({filler_label})<br>Cr_eq: %{{x:.2f}}<br>Ni_eq: %{{y:.2f}}<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[weld_pt[0]],
            y=[weld_pt[1]],
            mode="markers+text",
            marker=dict(size=15, color="#D55E00", symbol="star", line=dict(color="#0f172a", width=1.2)),
            text=[f"Weld ({dilution_pct:.0f}%)"],
            textposition="bottom right",
            textfont=dict(color="#0f172a", size=11),
            name=f"Weld Metal ({weld_region})",
            hovertemplate=(
                f"Weld Metal @ {dilution_pct:.1f}% dilution<br>"
                f"Region: {weld_region}<br>Cr_eq: %{{x:.2f}}<br>Ni_eq: %{{y:.2f}}<extra></extra>"
            ),
        )
    )

    fig.add_annotation(
        xref="paper",
        yref="paper",
        x=0.99,
        y=0.02,
        text="Adapted from Schaeffler (1949)",
        showarrow=False,
        xanchor="right",
        font=dict(size=10, color="#475569"),
        bgcolor="rgba(255,255,255,0.8)",
        bordercolor="#cbd5e1",
        borderwidth=1,
    )

    fig.update_layout(
        title=dict(text=f"Schaeffler (1949) Constitution Diagram — Weld Region: {weld_region}", font=dict(color="#0f172a")),
        font=dict(color="#0f172a"),
        xaxis=dict(
            title="Chromium Equivalent, Cr_eq = Cr + Mo + 1.5 Si + 0.5 Nb (wt% eq.)",
            range=[0, 40],
            dtick=5,
            gridcolor="rgba(148,163,184,0.3)",
            zeroline=False,
            color="#0f172a",
        ),
        yaxis=dict(
            title="Nickel Equivalent, Ni_eq = Ni + 30 C + 0.5 Mn (wt% eq.)",
            range=[0, 30],
            dtick=5,
            gridcolor="rgba(148,163,184,0.3)",
            zeroline=False,
            color="#0f172a",
        ),
        legend=dict(orientation="h", yanchor="bottom", y=-0.28, xanchor="center", x=0.5, font=dict(size=10, color="#0f172a")),
        margin=dict(l=60, r=25, t=55, b=95),
        height=520,
        plot_bgcolor="white",
        paper_bgcolor="white",
    )
    return fig


def plot_wrc1992_plotly(
    classifier: DiagramClassifier,
    base1_pt: Tuple[float, float],
    base2_pt: Tuple[float, float],
    avg_base_pt: Tuple[float, float],
    filler_pt: Tuple[float, float],
    weld_pt: Tuple[float, float],
    base1_label: str = "Base 1",
    base2_label: str = "Base 2",
    filler_label: str = "Filler",
    dilution_pct: float = 30.0,
    wrc_result: Optional[Mapping[str, Any]] = None,
) -> go.Figure:
    """Interactive Plotly WRC-1992 (Kotecki & Siewert, 1992) diagram."""
    fig = go.Figure()

    label_levels = {0, 2, 4, 6, 8, 10, 12, 16, 20, 24, 28, 30, 40, 50, 60, 70, 80, 90, 100}
    iso_df = classifier.wrc_iso_df
    for fn_val, grp in iso_df.groupby("fn_num", sort=True):
        grp_s = grp.sort_values("nieq")
        xs = grp_s["creq"].to_numpy()
        ys = grp_s["nieq"].to_numpy()
        is_major = int(round(fn_val)) in {0, 10, 20, 30, 40, 60, 80, 100}
        fig.add_trace(
            go.Scatter(
                x=xs,
                y=ys,
                mode="lines",
                line=dict(
                    color="#1d4ed8" if is_major else "#93c5fd",
                    width=1.8 if is_major else 0.9,
                    dash="dashdot" if int(round(fn_val)) == 0 else "solid",
                ),
                hovertemplate=f"Iso-FN: {int(round(fn_val))} FN<br>Cr_eq: %{{x:.2f}}<br>Ni_eq: %{{y:.2f}}<extra></extra>",
                showlegend=False,
            )
        )
        if int(round(fn_val)) in label_levels and len(xs) >= 2:
            # Place FN label near upper end (or bottom edge for high FN)
            idx = len(xs) - 1 if fn_val <= 30 else 0
            fig.add_annotation(
                x=float(xs[idx]),
                y=float(ys[idx]),
                text=f"{int(round(fn_val))}",
                showarrow=False,
                font=dict(size=9, color="#1e3a8a"),
                bgcolor="rgba(255,255,255,0.75)",
                borderpad=1,
            )

    # Solidification mode boundaries
    for bname, arr in classifier.wrc_boundaries.items():
        arr_s = arr[np.argsort(arr[:, 1])]
        fig.add_trace(
            go.Scatter(
                x=arr_s[:, 0],
                y=arr_s[:, 1],
                mode="lines",
                line=dict(color="#0f172a", width=2.0, dash="dash"),
                name=f"Boundary {bname}",
                hovertemplate=f"Solidification boundary {bname}<extra></extra>",
                showlegend=False,
            )
        )

    # Mode labels positioned to match Kotecki & Siewert (1992) Fig. 6
    for txt, x, y in [
        ("Mode A", 18.2, 16.5),
        ("Mode AF", 19.6, 14.3),
        ("Mode FA", 19.7, 12.1),
        ("Mode F", 22.0, 10.2),
    ]:
        fig.add_annotation(
            x=x,
            y=y,
            text=f"<b>{txt}</b>",
            showarrow=False,
            font=dict(size=10, color="#0f172a"),
            bgcolor="rgba(241,245,249,0.8)",
            bordercolor="#cbd5e1",
            borderwidth=1,
            borderpad=2,
        )

    # Dilution tie-line (extend to display arrow even if avg base lies off-diagram)
    fig.add_trace(
        go.Scatter(
            x=[avg_base_pt[0], filler_pt[0]],
            y=[avg_base_pt[1], filler_pt[1]],
            mode="lines",
            line=dict(color="#0f172a", width=2.2, dash="dot"),
            name="Dilution tie-line",
            hoverinfo="skip",
        )
    )

    in_b = wrc_result["in_bounds"] if wrc_result else False
    fn_txt = f"{wrc_result['fn']:.1f} FN" if (wrc_result and in_b and wrc_result["fn"] is not None) else "Out of bounds"
    mode_txt = wrc_result["mode"] if wrc_result else "?"

    # Plot only in-range (or slightly clipped annotation) points cleanly
    cr_lo, cr_hi, ni_lo, ni_hi = WRC_BOUNDS
    for pt, lbl, color, sym in [
        (base1_pt, base1_label, "#0072B2", "square"),
        (base2_pt, base2_label, "#009E73", "triangle-up"),
        (avg_base_pt, "Avg Base", "#334155", "diamond"),
        (filler_pt, filler_label, "#CC79A7", "hexagon"),
    ]:
        if cr_lo - 0.5 <= pt[0] <= cr_hi + 0.5 and ni_lo - 0.5 <= pt[1] <= ni_hi + 0.5:
            fig.add_trace(
                go.Scatter(
                    x=[pt[0]],
                    y=[pt[1]],
                    mode="markers+text",
                    marker=dict(size=10, color=color, symbol=sym, line=dict(color="white", width=1)),
                    text=[lbl],
                    textposition="top center",
                    textfont=dict(color="#0f172a", size=10.5),
                    name=lbl,
                    hovertemplate=f"{lbl}<br>Cr_eq: %{{x:.2f}}<br>Ni_eq: %{{y:.2f}}<extra></extra>",
                )
            )

    if cr_lo - 0.5 <= weld_pt[0] <= cr_hi + 0.5 and ni_lo - 0.5 <= weld_pt[1] <= ni_hi + 0.5:
        fig.add_trace(
            go.Scatter(
                x=[weld_pt[0]],
                y=[weld_pt[1]],
                mode="markers+text",
                marker=dict(size=15, color="#D55E00", symbol="star", line=dict(color="#0f172a", width=1.2)),
                text=[f"Weld ({fn_txt})"],
                textposition="bottom right",
                textfont=dict(color="#0f172a", size=11),
                name=f"Weld Metal ({fn_txt}, {mode_txt})",
                hovertemplate=(
                    f"Weld @ {dilution_pct:.1f}%<br>{fn_txt}, Mode {mode_txt}<br>"
                    f"Cr_eq: %{{x:.2f}}<br>Ni_eq: %{{y:.2f}}<extra></extra>"
                ),
            )
        )
    else:
        fig.add_annotation(
            xref="paper",
            yref="paper",
            x=0.02,
            y=0.98,
            text=(
                f"Weld point ({weld_pt[0]:.2f}, {weld_pt[1]:.2f}) is OUTSIDE WRC-1992 bounds<br>"
                "Check Schaeffler diagram for martensite risk."
            ),
            showarrow=False,
            xanchor="left",
            align="left",
            font=dict(size=10, color="#7f1d1d"),
            bgcolor="rgba(254,226,226,0.92)",
            bordercolor="#dc2626",
            borderwidth=1,
            borderpad=5,
        )

    fig.add_annotation(
        xref="paper",
        yref="paper",
        x=0.99,
        y=0.02,
        text="Adapted from Kotecki & Siewert (1992)",
        showarrow=False,
        xanchor="right",
        font=dict(size=10, color="#475569"),
        bgcolor="rgba(255,255,255,0.85)",
        bordercolor="#cbd5e1",
        borderwidth=1,
    )

    title_txt = (
        f"WRC-1992 Constitution Diagram — Weld: {fn_txt} (Mode {mode_txt})"
        if in_b
        else "WRC-1992 Constitution Diagram — Weld: Outside bounds (check Schaeffler)"
    )
    fig.update_layout(
        title=dict(text=title_txt, font=dict(color="#0f172a")),
        font=dict(color="#0f172a"),
        xaxis=dict(
            title="Chromium Equivalent, Cr_eq = Cr + Mo + 0.7 Nb (wt% eq.)",
            range=[17, 31],
            dtick=1,
            gridcolor="rgba(148,163,184,0.25)",
            color="#0f172a",
        ),
        yaxis=dict(
            title="Nickel Equivalent, Ni_eq = Ni + 35 C + 20 N + 0.25 Cu (wt% eq.)",
            range=[9, 18],
            dtick=1,
            gridcolor="rgba(148,163,184,0.25)",
            color="#0f172a",
        ),
        legend=dict(orientation="h", yanchor="bottom", y=-0.26, xanchor="center", x=0.5, font=dict(size=10, color="#0f172a")),
        margin=dict(l=60, r=25, t=55, b=90),
        height=520,
        plot_bgcolor="white",
        paper_bgcolor="white",
    )
    return fig


def plot_dilution_plotly(
    sweep_result: Mapping[str, Any],
    current_dilution_pct: float,
    fn_min: float = 3.0,
    fn_max: float = 12.0,
    filler_label: str = "Filler",
) -> go.Figure:
    """Interactive Plotly FN vs. Dilution (%) plot showing safe band and martensite onset."""
    df = sweep_result["sweep_df"]
    fig = go.Figure()

    # Typical arc-welding band 20-40%
    fig.add_vrect(
        x0=20,
        x1=40,
        fillcolor="rgba(59, 130, 246, 0.10)",
        line_width=0,
        annotation_text="Typical Arc-Welding Band (20–40%)",
        annotation_position="top left",
        annotation_yshift=-6,
        annotation_font=dict(size=9, color="#1d4ed8"),
    )

    # Safe FN horizontal band
    fig.add_hrect(
        y0=fn_min,
        y1=fn_max,
        fillcolor="rgba(34, 197, 94, 0.14)",
        line_width=1,
        line_dash="dot",
        line_color="#15803d",
        annotation_text=f"Safe FN Band ({fn_min:.1f}–{fn_max:.1f} FN)",
        annotation_position="top right",
        annotation_font=dict(size=9, color="#166534"),
    )

    # Martensite region shading
    m_onset = sweep_result.get("martensite_onset_pct")
    if m_onset is not None:
        fig.add_vrect(
            x0=m_onset,
            x1=100,
            fillcolor="rgba(220, 38, 38, 0.11)",
            line_width=0,
        )
        fig.add_vline(
            x=m_onset,
            line_color="#b91c1c",
            line_width=1.8,
            line_dash="dash",
            annotation_text=f"Martensite starts ({m_onset:.1f}%)",
            annotation_position="bottom right",
            annotation_yshift=12,
            annotation_font=dict(size=9, color="#991b1b"),
        )

    # In-bounds predicted FN curve
    in_df = df[df["wrc_in_bounds"] & df["fn_pred"].notna()]
    if not in_df.empty:
        fig.add_trace(
            go.Scatter(
                x=in_df["dilution_pct"],
                y=in_df["fn_pred"],
                mode="lines",
                line=dict(color="#0f172a", width=2.8),
                name=f"Predicted FN ({filler_label})",
                customdata=np.stack([in_df["region"], in_df["mode"]], axis=-1),
                hovertemplate=(
                    "Dilution: %{x:.1f}%<br>Predicted FN: %{y:.1f} FN<br>"
                    "Schaeffler: %{customdata[0]}<br>Mode: %{customdata[1]}<extra></extra>"
                ),
            )
        )

    # Out-of-bounds marker strip along y = -2 if any
    oob_df = df[~df["wrc_in_bounds"]]
    if not oob_df.empty:
        fig.add_trace(
            go.Scatter(
                x=oob_df["dilution_pct"],
                y=[-1.2] * len(oob_df),
                mode="markers",
                marker=dict(color="#64748b", size=4, symbol="x"),
                name="Outside WRC-1992 bounds",
                hovertemplate="Dilution: %{x:.1f}% — Outside WRC-1992 bounds<extra></extra>",
            )
        )

    # Current dilution vertical marker
    fig.add_vline(
        x=current_dilution_pct,
        line_color="#D55E00",
        line_width=2.2,
        annotation_text=f"Selected D = {current_dilution_pct:.1f}%",
        annotation_position="top",
        annotation_yshift=18,
        annotation_font=dict(size=10, color="#c2410c"),
    )

    y_max = max(25.0, fn_max + 8.0, float(in_df["fn_pred"].max()) * 1.12 if not in_df.empty else 25.0)
    fig.update_layout(
        title=dict(text=f"Dilution Explorer — Predicted FN vs. Dilution (%) using {filler_label}", font=dict(color="#0f172a")),
        font=dict(color="#0f172a"),
        xaxis=dict(title="Base-Metal Dilution (%)", range=[0, 100], dtick=10, gridcolor="rgba(148,163,184,0.25)", color="#0f172a"),
        yaxis=dict(title="Predicted Ferrite Number (FN)", range=[-2.5 if not oob_df.empty else 0, y_max], gridcolor="rgba(148,163,184,0.25)", color="#0f172a"),
        legend=dict(orientation="h", yanchor="bottom", y=-0.24, xanchor="center", x=0.5, font=dict(size=10, color="#0f172a")),
        margin=dict(l=60, r=25, t=78, b=80),
        height=450,
        plot_bgcolor="white",
        paper_bgcolor="white",
    )
    return fig


def plot_schaeffler_mpl(
    classifier: DiagramClassifier,
    points: Optional[List[Dict[str, Any]]] = None,
    tie_line: Optional[Tuple[Tuple[float, float], Tuple[float, float]]] = None,
    title: str = "Schaeffler (1949) Constitution Diagram",
) -> matplotlib.figure.Figure:
    """Publication-ready Matplotlib Schaeffler diagram for notebooks, reports, and Quarto site."""
    fig, ax = plt.subplots(figsize=(8.0, 5.8), dpi=180)
    for rname, verts in classifier.schaeffler_polygons.items():
        st = SCHAEFFLER_STYLE.get(rname, {"mpl_fill": "#eeeeee", "label": rname, "pos": (20, 15)})
        poly = mpatches.Polygon(verts, closed=True, facecolor=st["mpl_fill"], edgecolor="#334155", linewidth=1.2)
        ax.add_patch(poly)
        px, py = st["pos"]
        ax.text(px, py, st["label"], ha="center", va="center", fontsize=8.5, fontweight="bold", color="#0f172a")

    if tie_line is not None:
        (x1, y1), (x2, y2) = tie_line
        ax.plot([x1, x2], [y1, y2], "--", color="#0f172a", linewidth=1.8, label="Dilution tie-line", zorder=4)

    if points:
        for pt in points:
            ax.scatter(
                pt["x"], pt["y"],
                s=pt.get("size", 65),
                c=pt.get("color", "#D55E00"),
                marker=pt.get("marker", "o"),
                edgecolors="#0f172a",
                linewidths=0.8,
                label=pt.get("label"),
                zorder=5,
            )
            if pt.get("annotate"):
                ax.annotate(
                    pt["annotate"],
                    (pt["x"], pt["y"]),
                    textcoords="offset points",
                    xytext=pt.get("offset", (6, 5)),
                    fontsize=7.5,
                    color="#0f172a",
                    bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#94a3b8", alpha=0.85),
                )

    ax.set_xlim(0, 40)
    ax.set_ylim(0, 30)
    ax.set_xlabel("Chromium Equivalent, Cr_eq = Cr + Mo + 1.5 Si + 0.5 Nb (wt% eq.)")
    ax.set_ylabel("Nickel Equivalent, Ni_eq = Ni + 30 C + 0.5 Mn (wt% eq.)")
    ax.set_title(title, fontsize=11.5, fontweight="bold")
    ax.grid(True, linestyle=":", color="#94a3b8", alpha=0.5)
    ax.text(
        0.99, 0.02, "Adapted from Schaeffler (1949)",
        transform=ax.transAxes, ha="right", va="bottom",
        fontsize=8, color="#475569",
        bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#cbd5e1", alpha=0.9),
    )
    if points or tie_line:
        ax.legend(loc="upper left", fontsize=8, framealpha=0.92)
    fig.tight_layout()
    return fig


def plot_wrc1992_mpl(
    classifier: DiagramClassifier,
    points: Optional[List[Dict[str, Any]]] = None,
    tie_line: Optional[Tuple[Tuple[float, float], Tuple[float, float]]] = None,
    title: str = "WRC-1992 Constitution Diagram (Iso-FN & Solidification Modes)",
) -> matplotlib.figure.Figure:
    """Publication-ready Matplotlib WRC-1992 diagram for notebooks, reports, and Quarto site."""
    fig, ax = plt.subplots(figsize=(8.0, 5.8), dpi=180)

    label_levels = {0, 2, 4, 6, 8, 10, 12, 16, 20, 24, 30, 40, 50, 60, 80, 100}
    for fn_val, grp in classifier.wrc_iso_df.groupby("fn_num", sort=True):
        grp_s = grp.sort_values("nieq")
        xs = grp_s["creq"].to_numpy()
        ys = grp_s["nieq"].to_numpy()
        is_major = int(round(fn_val)) in {0, 10, 20, 30, 40, 60, 80, 100}
        ax.plot(
            xs, ys,
            color="#1d4ed8" if is_major else "#93c5fd",
            linewidth=1.4 if is_major else 0.75,
            linestyle="-." if int(round(fn_val)) == 0 else "-",
        )
        if int(round(fn_val)) in label_levels and len(xs) >= 2:
            idx = len(xs) - 1 if fn_val <= 30 else 0
            ax.text(
                float(xs[idx]), float(ys[idx]), f"{int(round(fn_val))}",
                fontsize=7.2, color="#1e3a8a", ha="center", va="center",
                bbox=dict(boxstyle="round,pad=0.1", fc="white", ec="none", alpha=0.8),
            )

    for bname, arr in classifier.wrc_boundaries.items():
        arr_s = arr[np.argsort(arr[:, 1])]
        ax.plot(arr_s[:, 0], arr_s[:, 1], "--", color="#0f172a", linewidth=1.6)

    for txt, x, y in [("A", 18.2, 16.5), ("AF", 19.4, 14.3), ("FA", 18.8, 12.1), ("F", 22.0, 10.2)]:
        ax.text(
            x, y, f"Mode {txt}", fontsize=8.5, fontweight="bold", ha="center", va="center",
            bbox=dict(boxstyle="round,pad=0.2", fc="#f1f5f9", ec="#94a3b8", alpha=0.9),
        )

    if tie_line is not None:
        (x1, y1), (x2, y2) = tie_line
        ax.plot([x1, x2], [y1, y2], ":", color="#0f172a", linewidth=1.8, label="Dilution tie-line", zorder=4)

    if points:
        for pt in points:
            ax.scatter(
                pt["x"], pt["y"],
                s=pt.get("size", 70),
                c=pt.get("color", "#D55E00"),
                marker=pt.get("marker", "o"),
                edgecolors="#0f172a",
                linewidths=0.8,
                label=pt.get("label"),
                zorder=5,
            )
            if pt.get("annotate"):
                ax.annotate(
                    pt["annotate"],
                    (pt["x"], pt["y"]),
                    textcoords="offset points",
                    xytext=pt.get("offset", (6, 4)),
                    fontsize=7.3,
                    color="#0f172a",
                    bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="#94a3b8", alpha=0.85),
                )

    ax.set_xlim(17, 31)
    ax.set_ylim(9, 18)
    ax.set_xlabel("Chromium Equivalent, Cr_eq = Cr + Mo + 0.7 Nb (wt% eq.)")
    ax.set_ylabel("Nickel Equivalent, Ni_eq = Ni + 35 C + 20 N + 0.25 Cu (wt% eq.)")
    ax.set_title(title, fontsize=11.5, fontweight="bold")
    ax.grid(True, linestyle=":", color="#cbd5e1", alpha=0.6)
    ax.text(
        0.99, 0.02, "Adapted from Kotecki & Siewert (1992)",
        transform=ax.transAxes, ha="right", va="bottom",
        fontsize=8, color="#475569",
        bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="#cbd5e1", alpha=0.9),
    )
    if points or tie_line:
        ax.legend(loc="lower left", fontsize=7.8, framealpha=0.92)
    fig.tight_layout()
    return fig


def plot_dilution_mpl(
    sweep_map: Mapping[str, Dict[str, Any]],
    fn_min: float = 3.0,
    fn_max: float = 12.0,
    title: str = "Predicted FN vs. Dilution — SS304 + A36 Dissimilar Joint",
) -> matplotlib.figure.Figure:
    """Publication-ready Matplotlib multi-filler dilution curve."""
    fig, ax = plt.subplots(figsize=(8.0, 4.9), dpi=180)
    ax.axvspan(20, 40, color="#dbeafe", alpha=0.55, label="Typical arc-welding band (20–40%)")
    ax.axhspan(fn_min, fn_max, color="#dcfce7", alpha=0.65, label=f"Safe FN band ({fn_min:.0f}–{fn_max:.0f} FN)")

    palette = {"ER308L": "#D55E00", "ER309L": "#009E73", "ER316L": "#0072B2", "ER312": "#CC79A7"}
    for fid, sw in sweep_map.items():
        df = sw["sweep_df"]
        in_df = df[df["wrc_in_bounds"] & df["fn_pred"].notna()]
        ax.plot(in_df["dilution_pct"], in_df["fn_pred"], label=fid, linewidth=2.2, color=palette.get(fid, "#334155"))
        mo = sw.get("martensite_onset_pct")
        if mo is not None and fid == "ER308L":
            ax.axvline(mo, color="#b91c1c", linestyle="--", linewidth=1.4, label=f"ER308L martensite onset ({mo:.1f}%)")

    ax.set_xlim(0, 75)
    ax.set_ylim(0, 78)
    ax.set_xlabel("Base-Metal Dilution (%)")
    ax.set_ylabel("Predicted WRC-1992 Ferrite Number (FN)")
    ax.set_title(title, fontsize=11.5, fontweight="bold")
    ax.grid(True, linestyle=":", color="#94a3b8", alpha=0.5)
    ax.legend(loc="upper right", fontsize=8, framealpha=0.92)
    fig.tight_layout()
    return fig
