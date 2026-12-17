"""Render a Plan JSON to a labelled PNG using matplotlib.

Debug / eyeball tool — no fidelity promises, just rooms, walls, dimensions
and the "Pre-design aid" stamp.  Use it before the frontend exists:

    python -m app.scripts.render_plan ..\\plan_library\\sample_01_clean.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MplPoly

from ..geometry.shapes import room_area, room_centroid, room_polygon
from ..geometry.units import ft_to_ft_in
from ..geometry.walls import regenerate_walls
from ..models.plan import Plan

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


def render(plan_path: Path, out_path: Path | None = None) -> Path:
    data = json.loads(plan_path.read_text(encoding="utf-8"))
    plan = Plan.model_validate(data)
    if not plan.walls:
        plan = plan.model_copy(update={"walls": regenerate_walls(plan)})

    plot = plan.plot
    fig, ax = plt.subplots(figsize=(8, 10))
    ax.set_aspect("equal")

    # Plot outline
    ax.add_patch(
        mpatches.Rectangle(
            (0, 0), plot.width_ft, plot.depth_ft,
            linewidth=2, edgecolor="black", facecolor="none",
        )
    )

    # Rooms
    for floor in plan.floors:
        for room in floor.rooms:
            color = ROOM_COLORS.get(room.type.value, "#eeeeee")
            coords = [(p.x, p.y) for p in room.polygon.outer]
            ax.add_patch(
                MplPoly(coords, closed=True, facecolor=color,
                        edgecolor="#555555", linewidth=0.5)
            )
            c = room_centroid(room)
            area = room_area(room)
            sp = room_polygon(room)
            minx, miny, maxx, maxy = sp.bounds
            width_ft = maxx - minx
            depth_ft = maxy - miny
            ax.text(
                c.x, c.y,
                f"{room.name}\n{ft_to_ft_in(width_ft)} × {ft_to_ft_in(depth_ft)}\n{area:.0f} sq ft",
                ha="center", va="center", fontsize=7,
            )

    # Walls
    for w in plan.walls:
        xs = [w.a.x, w.b.x]
        ys = [w.a.y, w.b.y]
        if w.exterior:
            ax.plot(xs, ys, color="black", linewidth=1.8)
        else:
            ax.plot(xs, ys, color="black", linewidth=1.0)

    # Overall dimensions
    ax.annotate(
        "", xy=(0, -1.5), xytext=(plot.width_ft, -1.5),
        arrowprops=dict(arrowstyle="<->", color="black"),
    )
    ax.text(plot.width_ft / 2, -2.8, ft_to_ft_in(plot.width_ft),
            ha="center", fontsize=9)
    ax.annotate(
        "", xy=(-1.5, 0), xytext=(-1.5, plot.depth_ft),
        arrowprops=dict(arrowstyle="<->", color="black"),
    )
    ax.text(-2.8, plot.depth_ft / 2, ft_to_ft_in(plot.depth_ft),
            ha="center", va="center", rotation=90, fontsize=9)

    # Road indicator (front is at y=0)
    ax.text(plot.width_ft / 2, -4.2,
            f"ROAD  (plot faces {plot.facing.value})",
            ha="center", fontsize=8, color="#888888")

    ax.set_xlim(-6, plot.width_ft + 4)
    ax.set_ylim(-6, plot.depth_ft + 4)
    ax.set_title(
        f"{plan_path.stem}\nPre-design aid — not an approved drawing",
        fontsize=10,
    )
    ax.set_axis_off()

    out = out_path if out_path else plan_path.with_suffix(".png")
    fig.savefig(out, dpi=120, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {out}")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("plan", type=Path, help="path to a Plan JSON file")
    ap.add_argument("--out", type=Path, default=None,
                    help="output PNG path (default: beside the input, .png)")
    args = ap.parse_args()
    render(args.plan, args.out)


if __name__ == "__main__":
    main()
