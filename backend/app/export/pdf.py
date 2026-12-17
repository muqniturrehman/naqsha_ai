"""Multi-page PDF export of a plan + compliance report.

Pages:
  1. 2D plan to scale, with dimensions, room labels, north arrow,
     plot + setback lines, and a title block.
  2. Compliance report: Legal and Recommendations, with the
     provisional badge and clause references.
  3. (optional) 3D snapshot captured on the client and sent as a
     base64-encoded PNG.

We build the PDF with matplotlib's `PdfPages` because matplotlib is
already a dep for `render_plan.py` — no new library.

Every exported file carries the mandatory stamp:
    "Pre-design aid — not an approved drawing."
(CLAUDE.md non-negotiable rule.)
"""
from __future__ import annotations

import base64
import binascii
import io
from datetime import datetime, timezone

import matplotlib

matplotlib.use("Agg", force=True)   # headless; must be set before pyplot import

import matplotlib.image as mpimg  # noqa: E402
import matplotlib.patches as mpatches  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Polygon as MplPoly  # noqa: E402

from ..geometry.shapes import room_area, room_centroid
from ..geometry.units import ft_to_ft_in, sq_ft_to_marla
from ..geometry.walls import regenerate_walls
from ..models.compliance import ComplianceReport
from ..models.plan import Plan

PRE_DESIGN_STAMP = "Pre-design aid — not an approved drawing."

ROOM_COLORS: dict[str, str] = {
    "bedroom": "#cce5ff",
    "master_bedroom": "#99c6ff",
    "bathroom": "#dddddd",
    "attached_bath": "#e8e8e8",
    "kitchen": "#ffe3b3",
    "drawing_room": "#ffd1d1",
    "dining": "#ffd9b3",
    "tv_lounge": "#ffc0cb",
    "car_porch": "#e0e0e0",
    "lawn": "#c6e6c6",
    "store": "#f0f0f0",
    "servant_quarter": "#dcdcdc",
    "stair": "#d9d9d9",
    "lobby": "#f5f5f5",
    "laundry": "#f0f0f0",
    "open_courtyard": "#d7f1d7",
    "prayer_room": "#e9d9ff",
    "other": "#eeeeee",
}


def build_pdf(
    plan: Plan,
    report: ComplianceReport,
    project_name: str = "Untitled 5-marla",
    snapshot_png_b64: str | None = None,
) -> bytes:
    """Build the PDF document and return the raw bytes."""
    if not plan.walls:
        plan = plan.model_copy(update={"walls": regenerate_walls(plan)})

    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        _page_plan(pdf, plan, project_name)
        _page_compliance(pdf, plan, report, project_name)
        if snapshot_png_b64:
            _page_snapshot(pdf, snapshot_png_b64, project_name)

        # PDF metadata (small nicety, visible in a reader's "properties").
        d = pdf.infodict()
        d["Title"] = f"NaqshaAI — {project_name}"
        d["Author"] = "NaqshaAI"
        d["Subject"] = PRE_DESIGN_STAMP
        d["Keywords"] = "LDA, 5 marla, floor plan, pre-design"
        d["CreationDate"] = datetime.now(timezone.utc)
        d["ModDate"] = datetime.now(timezone.utc)

    buf.seek(0)
    return buf.getvalue()


# ---------- page 1: plan ----------

def _page_plan(pdf: PdfPages, plan: Plan, project_name: str) -> None:
    plot = plan.plot
    area_sqft = plot.width_ft * plot.depth_ft
    marla = sq_ft_to_marla(area_sqft)

    # A4 portrait: 8.27 x 11.69 in.
    fig = plt.figure(figsize=(8.27, 11.69))
    gs = fig.add_gridspec(nrows=10, ncols=1, hspace=0.3)
    ax = fig.add_subplot(gs[0:8, 0])   # drawing area
    ax.set_aspect("equal")

    # Plot outline
    ax.add_patch(mpatches.Rectangle(
        (0, 0), plot.width_ft, plot.depth_ft,
        linewidth=2, edgecolor="black", facecolor="none",
    ))

    # Rooms
    for floor in plan.floors:
        for room in floor.rooms:
            pts = [(p.x, p.y) for p in room.polygon.outer]
            colour = ROOM_COLORS.get(room.type.value, "#eeeeee")
            ax.add_patch(MplPoly(
                pts, closed=True, facecolor=colour,
                edgecolor="#333333", linewidth=0.6,
            ))
            c = room_centroid(room)
            cx, cy = c.x, c.y
            a_ft2 = room_area(room)
            xs = [p.x for p in room.polygon.outer]
            ys = [p.y for p in room.polygon.outer]
            w = max(xs) - min(xs)
            h = max(ys) - min(ys)
            ax.text(cx, cy + 0.6, room.name,
                    ha="center", va="center", fontsize=7, fontweight="bold")
            ax.text(cx, cy - 0.6,
                    f"{ft_to_ft_in(w)} x {ft_to_ft_in(h)}\n"
                    f"{a_ft2:.0f} sq ft",
                    ha="center", va="center", fontsize=6)

    # Walls (over rooms, under annotations)
    for wall in plan.walls:
        ax.plot(
            [wall.a.x, wall.b.x], [wall.a.y, wall.b.y],
            color="#111" if wall.exterior else "#444",
            linewidth=2.0 if wall.exterior else 1.0,
            solid_capstyle="round",
        )

    # Openings (small gap markers on the wall)
    for op in plan.openings or []:
        wall = next((w for w in plan.walls if str(w.id) == str(op.wall_id)), None)
        if wall is None:
            continue
        dx = wall.b.x - wall.a.x
        dy = wall.b.y - wall.a.y
        length = (dx * dx + dy * dy) ** 0.5
        if length < 1e-6:
            continue
        ux, uy = dx / length, dy / length
        cx = wall.a.x + ux * (op.offset_ft + op.width_ft / 2)
        cy = wall.a.y + uy * (op.offset_ft + op.width_ft / 2)
        hx, hy = ux * op.width_ft / 2, uy * op.width_ft / 2
        colour = "#0f766e" if op.kind == "door" else "#0369a1" if op.kind == "window" else "#6366f1"
        ax.plot([cx - hx, cx + hx], [cy - hy, cy + hy],
                color="white", linewidth=4.5, solid_capstyle="butt")
        ax.plot([cx - hx, cx + hx], [cy - hy, cy + hy],
                color=colour, linewidth=2.0, solid_capstyle="butt")

    # North arrow (top-right corner outside the plot)
    nx, ny = plot.width_ft + 2.0, plot.depth_ft - 3.0
    ax.annotate("N", xy=(nx, ny + 2.0), ha="center", fontsize=8,
                fontweight="bold")
    ax.annotate("", xy=(nx, ny + 1.5), xytext=(nx, ny - 0.5),
                arrowprops=dict(arrowstyle="-|>", color="black", lw=1.2))

    # Road label at y=0
    ax.text(plot.width_ft / 2, -1.5,
            f"Road ({plot.facing.value}-facing)",
            ha="center", va="center", fontsize=7, color="#555",
            style="italic")

    # Scale note
    page_in_w = 6.3  # usable inches on A4 after margins
    scale = plot.width_ft / page_in_w  # feet per inch, approximate
    ax.set_xlabel(f"Scale ~ 1\" = {scale:.1f} ft "
                  f"(1:{int(scale * 12):d} ft-inches)", fontsize=7)
    ax.set_xlim(-3, plot.width_ft + 5)
    ax.set_ylim(-3, plot.depth_ft + 5)
    ax.tick_params(labelsize=6)
    ax.grid(True, linestyle=":", linewidth=0.3, color="#bbb")
    ax.set_title(f"{project_name} — 2D plan", fontsize=10, fontweight="bold", pad=10)

    # Title block in the lower band
    tb = fig.add_subplot(gs[8:10, 0])
    tb.axis("off")
    now = datetime.now(timezone.utc).astimezone()
    rows = [
        ("Project",           project_name),
        ("Plot size",         f"{plot.width_ft:.1f} ft x {plot.depth_ft:.1f} ft  "
                              f"({area_sqft:.0f} sq ft, {marla:.1f} marla)"),
        ("Facing",            f"{plot.facing.value} (road on front)"),
        ("Authority",         plot.authority or "LDA"),
        ("Rooms",             f"{sum(len(f.rooms) for f in plan.floors)} rooms "
                              f"across {len(plan.floors)} floor(s)"),
        ("Generated",         now.strftime("%Y-%m-%d %H:%M %Z")),
    ]
    text_lines = [f"{k:<12}  {v}" for k, v in rows]
    tb.text(0.01, 0.92, "\n".join(text_lines), fontsize=8, va="top",
            family="monospace")
    tb.text(0.01, 0.08,
            PRE_DESIGN_STAMP + "  —  NaqshaAI (FYP, PUCIT 2026)",
            fontsize=7.5, color="#b45309", fontweight="bold")

    pdf.savefig(fig, bbox_inches="tight")
    plt.close(fig)


# ---------- page 2: compliance ----------

def _page_compliance(
    pdf: PdfPages, plan: Plan, report: ComplianceReport, project_name: str,
) -> None:
    fig = plt.figure(figsize=(8.27, 11.69))
    ax = fig.add_subplot(1, 1, 1)
    ax.axis("off")

    lines: list[tuple[str, dict]] = []

    def add(s: str, **kw) -> None:
        lines.append((s, kw))

    add(f"{project_name} — Compliance report",
        fontsize=12, fontweight="bold")
    add(PRE_DESIGN_STAMP, fontsize=8, color="#b45309", fontweight="bold")
    add("")
    verdict = "Legally compliant" if report.is_legally_compliant else "Legal issues found"
    add(f"Verdict: {verdict}",
        fontsize=10, fontweight="bold",
        color="#047857" if report.is_legally_compliant else "#b91c1c")
    if report.is_legally_compliant and not report.is_legally_compliant_including_provisional:
        add("  (Clean on verified rules; some provisional rules still flagged.)",
            fontsize=8, color="#b45309")
    add("")

    for title, group, summary, kind in (
        ("LEGAL (LDA bylaws)",
         report.legal, report.legal_summary, "bylaw"),
        ("RECOMMENDATIONS (advice)",
         report.recommendations, report.recommendations_summary, "advice"),
    ):
        add(f"{title}", fontsize=10, fontweight="bold")
        add(
            f"  {summary.passed}/{summary.total} pass · "
            f"{summary.failed} fail · {summary.not_applicable} n/a · "
            f"{summary.provisional_findings} provisional",
            fontsize=8, color="#555",
        )
        add("")
        if not group:
            add("  (none)", fontsize=8, color="#888")
            add("")
            continue
        for f in group:
            icon = "PASS" if f.status == "pass" else "FAIL" if f.status == "fail" else "N/A "
            color = "#047857" if f.status == "pass" else (
                "#b91c1c" if kind == "bylaw" else "#b45309"
            ) if f.status == "fail" else "#777"
            prov = "  [PROVISIONAL]" if f.provisional else ""
            add(f"{icon}  {f.rule_title}{prov}",
                fontsize=9, color=color, fontweight="bold")
            add(f"       {f.message}",
                fontsize=8, color="#333")
            if f.measured is not None and f.limit is not None:
                add(f"       measured: {f.measured} {f.unit or ''}  vs  "
                    f"limit: {f.limit} {f.unit or ''}",
                    fontsize=8, color="#555")
            if f.clause:
                add(f"       clause: {f.clause}",
                    fontsize=8, color="#555")
            if f.status == "fail" and f.fix_hint:
                add(f"       fix: {f.fix_hint}",
                    fontsize=8, color="#555", style="italic")
            add("")
        add("")

    # Render as a single vertical block.
    y = 0.98
    for s, kw in lines:
        ax.text(0.02, y, s, transform=ax.transAxes, va="top", ha="left", **kw)
        y -= 0.016 + (kw.get("fontsize", 8) / 900.0)
        if y < 0.03:
            # Spill to a continuation page.
            pdf.savefig(fig, bbox_inches="tight")
            plt.close(fig)
            fig = plt.figure(figsize=(8.27, 11.69))
            ax = fig.add_subplot(1, 1, 1)
            ax.axis("off")
            ax.text(0.02, 0.98, f"{project_name} — Compliance (cont.)",
                    transform=ax.transAxes, va="top", fontsize=11,
                    fontweight="bold")
            y = 0.94
    pdf.savefig(fig, bbox_inches="tight")
    plt.close(fig)


# ---------- page 3: optional 3D snapshot ----------

def _page_snapshot(
    pdf: PdfPages, snapshot_png_b64: str, project_name: str,
) -> None:
    try:
        raw = base64.b64decode(snapshot_png_b64, validate=True)
    except (ValueError, binascii.Error):
        return  # silently skip on bad input — PDF still has pages 1 and 2
    try:
        img = mpimg.imread(io.BytesIO(raw), format="png")
    except Exception:
        return

    fig = plt.figure(figsize=(8.27, 11.69))
    ax = fig.add_subplot(1, 1, 1)
    ax.imshow(img)
    ax.set_title(f"{project_name} — 3D view", fontsize=10,
                 fontweight="bold")
    ax.axis("off")
    fig.text(0.02, 0.02, PRE_DESIGN_STAMP,
             fontsize=7.5, color="#b45309", fontweight="bold")
    pdf.savefig(fig, bbox_inches="tight")
    plt.close(fig)


__all__ = ["build_pdf", "PRE_DESIGN_STAMP"]
