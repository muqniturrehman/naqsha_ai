"""Multi-page PDF export of a plan + compliance report.

Pages:
  1. Cover: project, plot, headline score / covered area / indicative
     cost, plan thumbnail and the pre-design stamp.
  2. 2D plan to scale, with dimensions, room labels, north arrow,
     plot + setback lines, and a title block.
  3. Area schedule: room-by-room ft-in, sq ft, % of plot, coverage, FAR
     (limits read from the YAML rules, marked provisional when unverified).
  4. Indicative PKR cost + grey-structure materials.
  5. Compliance report: Legal and Recommendations, with the
     provisional badge and clause references.
  6. (optional) 3D snapshot captured on the client and sent as a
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
from datetime import UTC, datetime

import matplotlib

matplotlib.use("Agg", force=True)   # headless; must be set before pyplot import

import matplotlib.image as mpimg  # noqa: E402
import matplotlib.patches as mpatches  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Polygon as MplPoly  # noqa: E402

from ..ai.evaluator import score_plan
from ..estimate import AreaSchedule, CostEstimate, area_schedule, estimate_cost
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
    cost_tier: str = "standard",
    rate_per_sqft: float | None = None,
) -> bytes:
    """Build the PDF document and return the raw bytes."""
    if not plan.walls:
        plan = plan.model_copy(update={"walls": regenerate_walls(plan)})

    schedule = area_schedule(plan)
    cost = estimate_cost(plan, cost_tier, rate_per_sqft)  # type: ignore[arg-type]
    score = score_plan(plan, report)

    buf = io.BytesIO()
    with PdfPages(buf) as pdf:
        _page_cover(pdf, plan, report, project_name, schedule, cost, score.total)
        _page_plan(pdf, plan, project_name)
        _page_schedule(pdf, plan, schedule, project_name)
        _page_cost(pdf, cost, project_name)
        _page_compliance(pdf, plan, report, project_name)
        if snapshot_png_b64:
            _page_snapshot(pdf, snapshot_png_b64, project_name)

        # PDF metadata (small nicety, visible in a reader's "properties").
        d = pdf.infodict()
        d["Title"] = f"NaqshaAI — {project_name}"
        d["Author"] = "NaqshaAI"
        d["Subject"] = PRE_DESIGN_STAMP
        d["Keywords"] = "LDA, 5 marla, floor plan, pre-design"
        d["CreationDate"] = datetime.now(UTC)
        d["ModDate"] = datetime.now(UTC)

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
    now = datetime.now(UTC).astimezone()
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

    _stamp(fig)
    pdf.savefig(fig, bbox_inches="tight")
    plt.close(fig)


# ---------- shared page furniture ----------

BRAND = "#0f766e"
A4 = (8.27, 11.69)


def fmt_pkr(v: float) -> str:
    """PKR in the units Pakistani clients use (lakh / crore)."""
    if v >= 1e7:
        return f"PKR {v / 1e7:.2f} crore"
    if v >= 1e5:
        return f"PKR {v / 1e5:.1f} lakh"
    return f"PKR {v:,.0f}"


def _stamp(fig) -> None:
    """Rubber-stamp style 'Pre-design aid' mark, top-right of every page."""
    fig.text(0.97, 0.985, "PRE-DESIGN AID\nnot an approved drawing",
             ha="right", va="top", fontsize=7.5, fontweight="bold",
             color="#b91c1c", rotation=0, linespacing=1.1,
             bbox=dict(boxstyle="round,pad=0.35", fc="#fff5f5", ec="#b91c1c", lw=1.2))


def _header(fig, title: str, project_name: str) -> None:
    fig.text(0.07, 0.955, title, fontsize=15, fontweight="bold", color="#111")
    fig.text(0.07, 0.935, f"{project_name}  ·  NaqshaAI", fontsize=8.5, color="#666")
    fig.add_artist(mpatches.Rectangle((0.07, 0.926), 0.86, 0.0015,
                                      transform=fig.transFigure, color=BRAND))
    fig.text(0.07, 0.025, PRE_DESIGN_STAMP + "  —  NaqshaAI (FYP, PUCIT 2026)",
             fontsize=7, color="#b45309", fontweight="bold")
    _stamp(fig)


def _table(fig, rect, header, rows, col_w, aligns=None, font=8, zebra=True,
           bold_last=False) -> None:
    ax = fig.add_axes(rect)
    ax.axis("off")
    n = len(rows) + 1
    h = 1.0 / max(n, 1)
    xs = [0.0]
    for w in col_w[:-1]:
        xs.append(xs[-1] + w)
    aligns = aligns or ["left"] * len(header)
    for ci, txt in enumerate(header):
        x = xs[ci] + (0.01 if aligns[ci] == "left" else col_w[ci] - 0.01)
        ax.text(x, 1 - h / 2, txt, ha=aligns[ci], va="center", fontsize=font,
                fontweight="bold", color="white")
    ax.add_patch(mpatches.Rectangle((0, 1 - h), 1, h, color=BRAND))
    for ri, row in enumerate(rows):
        y = 1 - (ri + 2) * h
        if zebra and ri % 2 == 1:
            ax.add_patch(mpatches.Rectangle((0, y), 1, h, color="#f3f4f6"))
        last = bold_last and ri == len(rows) - 1
        if last:
            ax.add_patch(mpatches.Rectangle((0, y), 1, h, color="#ccfbf1"))
        for ci, txt in enumerate(row):
            x = xs[ci] + (0.01 if aligns[ci] == "left" else col_w[ci] - 0.01)
            ax.text(x, y + h / 2, str(txt), ha=aligns[ci], va="center", fontsize=font,
                    fontweight="bold" if last else "normal", color="#111")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)


def _mini_plan(ax, plan: Plan) -> None:
    ax.set_aspect("equal")
    ax.axis("off")
    pw, pd = plan.plot.width_ft, plan.plot.depth_ft
    ax.add_patch(mpatches.Rectangle((0, 0), pw, pd, fill=False, lw=1.5, ec="#111"))
    for floor in plan.floors[:1]:
        for room in floor.rooms:
            pts = [(p.x, p.y) for p in room.polygon.outer]
            ax.add_patch(MplPoly(pts, closed=True,
                                 facecolor=ROOM_COLORS.get(room.type.value, "#eee"),
                                 edgecolor="#333", lw=0.6))
            c = room_centroid(room)
            ax.text(c.x, c.y, room.name, ha="center", va="center", fontsize=5.5)
    ax.set_xlim(-1, pw + 1)
    ax.set_ylim(-1, pd + 1)


# ---------- cover ----------

def _page_cover(pdf, plan: Plan, report: ComplianceReport, project_name: str,
                schedule: AreaSchedule, cost: CostEstimate, score: float) -> None:
    fig = plt.figure(figsize=A4)
    fig.add_artist(mpatches.Rectangle((0, 0.78), 1, 0.22, transform=fig.transFigure,
                                      color=BRAND))
    fig.text(0.07, 0.93, "NaqshaAI", fontsize=13, color="#99f6e4", fontweight="bold")
    fig.text(0.07, 0.865, project_name, fontsize=24, color="white", fontweight="bold")
    plot = plan.plot
    fig.text(0.07, 0.825,
             f"{schedule.plot_marla:g} marla  ·  {plot.width_ft:g} x {plot.depth_ft:g} ft  ·  "
             f"{plot.facing.value}-facing  ·  {plot.authority or 'LDA'} Lahore",
             fontsize=10.5, color="#e6fffa")
    # KPI tiles
    legal_fail = sum(1 for f in report.legal if f.status == "fail")
    legal_prov = sum(1 for f in report.legal if f.status == "fail" and f.provisional)
    advice_fail = sum(1 for f in report.recommendations if f.status == "fail")
    tiles = [
        ("Design score", f"{score:.0f}/100", "deterministic, rule-based"),
        ("Covered area", f"{schedule.covered_area_sqft:,.0f} sq ft",
         f"coverage {schedule.coverage_pct:.0f}% · FAR {schedule.far:.2f}"),
        ("Indicative cost", fmt_pkr(cost.total),
         f"{cost.tier.title()} · PKR {cost.rate_per_sqft:,.0f}/sq ft"),
        ("Checks", f"{legal_fail} legal · {advice_fail} advice",
         f"issues flagged; {legal_prov} provisional"),
    ]
    for i, (k, v, sub) in enumerate(tiles):
        x = 0.07 + i * 0.218
        fig.add_artist(mpatches.FancyBboxPatch(
            (x, 0.67), 0.2, 0.085, boxstyle="round,pad=0.005,rounding_size=0.01",
            transform=fig.transFigure, fc="#f8fafc", ec="#e5e7eb"))
        fig.text(x + 0.012, 0.735, k.upper(), fontsize=6.5, color="#6b7280", fontweight="bold")
        fig.text(x + 0.012, 0.705, v, fontsize=10.5, color="#111", fontweight="bold")
        fig.text(x + 0.012, 0.683, sub, fontsize=6, color="#6b7280")
    ax = fig.add_axes([0.2, 0.17, 0.6, 0.47])
    _mini_plan(ax, plan)
    ax.text(plan.plot.width_ft / 2, -0.6, f"Road ({plot.facing.value}-facing)", ha="center",
            va="top", fontsize=7, color="#6b7280", style="italic")
    # Big stamp
    fig.text(0.5, 0.105, "PRE-DESIGN AID — NOT AN APPROVED DRAWING",
             ha="center", fontsize=12, fontweight="bold", color="#b91c1c",
             bbox=dict(boxstyle="round,pad=0.6", fc="#fff5f5", ec="#b91c1c", lw=2))
    fig.text(0.5, 0.06,
             "Generated by NaqshaAI. Compliance checks are deterministic and rule-based; "
             "rules marked Provisional are\nnot yet confirmed against the LDA Building & "
             "Zoning Regulations. Consult a licensed architect before construction.",
             ha="center", fontsize=7, color="#6b7280")
    fig.text(0.5, 0.025, datetime.now(UTC).astimezone().strftime("%d %B %Y"),
             ha="center", fontsize=7.5, color="#6b7280")
    pdf.savefig(fig)
    plt.close(fig)


# ---------- area schedule ----------

def _page_schedule(pdf, plan: Plan, sch: AreaSchedule, project_name: str) -> None:
    fig = plt.figure(figsize=A4)
    _header(fig, "Area schedule", project_name)
    rows = [[r.name, r.type.replace("_", " "), r.size_ft_in, f"{r.area_sqft:,.0f}",
             f"{r.pct_of_plot:.1f}%", "yes" if r.covered else "open"] for r in sch.rows]
    rows.append(["Total", "", "", f"{sch.total_room_area_sqft:,.0f}",
                 f"{100 * sch.total_room_area_sqft / sch.plot_area_sqft:.1f}%", ""])
    top = 0.9
    height = min(0.62, 0.026 * (len(rows) + 1))
    _table(fig, [0.07, top - height, 0.86, height],
           ["Room", "Type", "Size (W x D)", "Sq ft", "% of plot", "Covered"], rows,
           [0.26, 0.2, 0.22, 0.1, 0.12, 0.1],
           ["left", "left", "left", "right", "right", "right"], bold_last=True)

    def lim(l, unit):  # noqa: E741
        if l is None:
            return "no rule loaded"
        tag = "  (Provisional)" if l.provisional else ""
        return f"limit {l.limit:g}{unit}{tag}"

    y = top - height - 0.05
    summary = [
        ("Plot area", f"{sch.plot_area_sqft:,.0f} sq ft  ({sch.plot_marla:g} marla)"),
        ("Covered area (ground)", f"{sch.covered_area_sqft:,.0f} sq ft"),
        ("Ground coverage", f"{sch.coverage_pct:.1f}%   —   {lim(sch.coverage_limit, '%')}"),
        ("FAR", f"{sch.far:.2f}   —   {lim(sch.far_limit, '')}"),
    ]
    for k, v in summary:
        fig.text(0.07, y, k, fontsize=9, color="#374151", fontweight="bold")
        fig.text(0.36, y, v, fontsize=9, color="#111")
        y -= 0.028
    fig.text(0.07, y - 0.01,
             "Covered area follows the rule engine's basis: open sehan, lawn and car porch are "
             "excluded.\nLimits come from rules/lda_5marla.yaml; Provisional = clause not yet "
             "verified against LDA BZR 2019.", fontsize=7, color="#6b7280")
    pdf.savefig(fig)
    plt.close(fig)


# ---------- cost ----------

def _page_cost(pdf, cost: CostEstimate, project_name: str) -> None:
    fig = plt.figure(figsize=A4)
    _header(fig, "Indicative cost & materials", project_name)
    fig.text(0.07, 0.885, fmt_pkr(cost.total), fontsize=26, fontweight="bold", color=BRAND)
    fig.text(0.07, 0.86,
             f"{cost.costed_area_sqft:,.0f} sq ft built-up  x  PKR {cost.rate_per_sqft:,.0f}/sq ft  "
             f"({cost.tier.title()}{', custom rate' if cost.rate_is_custom else ''})",
             fontsize=9, color="#374151")
    tiers = "   ·   ".join(f"{t.label}: PKR {t.rate_per_sqft:,.0f}/sq ft" for t in cost.tiers)
    fig.text(0.07, 0.84, "Tiers — " + tiers, fontsize=7.5, color="#6b7280")
    rows = [[m.label, f"{m.qty:,.0f} {m.unit}", f"{m.unit_price:,.0f}", f"{m.cost:,.0f}"]
            for m in cost.materials]
    rows.append(["Labour", f"{cost.costed_area_sqft:,.0f} sq ft",
                 f"{cost.labour_per_sqft:,.0f}", f"{cost.labour_total:,.0f}"])
    rows.append(["Grey structure (materials + labour)", "", "",
                 f"{cost.grey_structure_total:,.0f}"])
    _table(fig, [0.07, 0.56, 0.86, 0.25],
           ["Item", "Quantity", "Unit price (PKR)", "Cost (PKR)"], rows,
           [0.42, 0.2, 0.18, 0.2], ["left", "right", "right", "right"], bold_last=True)
    # split bar
    ax = fig.add_axes([0.07, 0.47, 0.86, 0.045])
    ax.axis("off")
    g = cost.grey_structure_total / cost.total if cost.total else 0
    g = min(g, 1.0)
    ax.barh([0], [g], color=BRAND, height=0.6)
    ax.barh([0], [1 - g], left=[g], color="#99f6e4", height=0.6)
    ax.set_xlim(0, 1)
    ax.text(0.01, 0, f"Grey structure {fmt_pkr(cost.grey_structure_total)}", va="center",
            fontsize=8, color="white", fontweight="bold")
    ax.text(0.99, 0, f"Finishing & services {fmt_pkr(cost.finishing_and_services)}",
            va="center", ha="right", fontsize=8, color="#134e4a", fontweight="bold")
    fig.text(0.07, 0.43, cost.disclaimer, fontsize=7.5, color="#6b7280", wrap=True)
    fig.text(0.07, 0.405, "Quantities use mid-range thumb rules per sq ft of built-up area; "
             "real quantities depend on structure (load-bearing vs frame) and storeys.",
             fontsize=7.5, color="#6b7280")
    pdf.savefig(fig)
    plt.close(fig)


# ---------- page: compliance ----------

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
    _stamp(fig)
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
            _stamp(fig)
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
    _stamp(fig)
    pdf.savefig(fig, bbox_inches="tight")
    plt.close(fig)


__all__ = ["build_pdf", "PRE_DESIGN_STAMP"]
