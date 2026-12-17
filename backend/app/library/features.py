"""Feature extraction for library retrieval.

The same `Features` dataclass is produced from a `Plan` (via
`features_from_plan`) and from a `Brief` + `Plot` (via `features_from_brief`).
Fields that cannot be derived from a brief (e.g. covered-area ratio, exact
kitchen position) are set to None; the distance function treats None as
"don't care".
"""
from __future__ import annotations

from dataclasses import dataclass

from ..geometry.shapes import covered_area, room_centroid
from ..models.plan import Brief, Plan, Plot

KITCHEN_FRONT_MAX = 1.0 / 3.0   # kitchen centroid y / depth < 0.33 => "front"
KITCHEN_REAR_MIN = 2.0 / 3.0    # > 0.66 => "rear"; between => "middle"


@dataclass(frozen=True)
class Features:
    plot_width_ft: float
    plot_depth_ft: float
    plot_area_sqft: float
    facing: str                           # "N" | "NE" | "E" | ... | "NW"
    bedrooms: int                         # count of bedroom + master_bedroom
    bathrooms: int                        # count of bathroom + attached_bath
    has_drawing_room: bool
    has_tv_lounge: bool
    has_car_porch: bool
    has_servant_quarter: bool
    has_sehan: bool | None             # None when the brief does not ask
    kitchen_position: str | None       # "front" | "middle" | "rear" | None
    covered_ratio: float | None        # 0..1, None for Brief

    def as_dict(self) -> dict:
        from dataclasses import asdict
        return asdict(self)


# ---------- Extraction ----------

def features_from_plan(plan: Plan) -> Features:
    plot = plan.plot
    rooms = [r for f in plan.floors for r in f.rooms]
    bedrooms = sum(1 for r in rooms if r.type.value in ("bedroom", "master_bedroom"))
    bathrooms = sum(1 for r in rooms if r.type.value in ("bathroom", "attached_bath"))
    has_drawing = any(r.type.value == "drawing_room" for r in rooms)
    has_tv = any(r.type.value == "tv_lounge" for r in rooms)
    has_cp = any(r.type.value == "car_porch" for r in rooms)
    has_servant = any(r.type.value == "servant_quarter" for r in rooms)
    has_sehan = any(r.type.value == "open_courtyard" for r in rooms)

    kitchen_pos = _kitchen_position(plan, plot)
    plot_area = plot.width_ft * plot.depth_ft
    covered = covered_area(plan, floor_index=0)
    ratio = covered / plot_area if plot_area > 0 else None

    return Features(
        plot_width_ft=plot.width_ft,
        plot_depth_ft=plot.depth_ft,
        plot_area_sqft=plot_area,
        facing=plot.facing.value,
        bedrooms=bedrooms,
        bathrooms=bathrooms,
        has_drawing_room=has_drawing,
        has_tv_lounge=has_tv,
        has_car_porch=has_cp,
        has_servant_quarter=has_servant,
        has_sehan=has_sehan,
        kitchen_position=kitchen_pos,
        covered_ratio=ratio,
    )


def features_from_brief(brief: Brief, plot: Plot) -> Features:
    plot_area = plot.width_ft * plot.depth_ft
    return Features(
        plot_width_ft=plot.width_ft,
        plot_depth_ft=plot.depth_ft,
        plot_area_sqft=plot_area,
        facing=plot.facing.value,
        bedrooms=brief.bedrooms,
        bathrooms=brief.bathrooms,
        has_drawing_room=brief.needs_drawing_room,
        has_tv_lounge=brief.needs_tv_lounge,
        has_car_porch=brief.needs_car_porch,
        has_servant_quarter=brief.needs_servant_quarter,
        # A brief that asks for a sehan is a real preference; one that does
        # not mention it says nothing either way.
        has_sehan=True if brief.needs_sehan else None,
        kitchen_position=None,       # brief does not say
        covered_ratio=None,
    )


def _kitchen_position(plan: Plan, plot: Plot) -> str | None:
    kitchens = [
        r for f in plan.floors for r in f.rooms
        if r.type.value == "kitchen"
    ]
    if not kitchens:
        return None
    # Use the first (and usually only) kitchen's centroid.
    c = room_centroid(kitchens[0])
    frac = c.y / plot.depth_ft if plot.depth_ft > 0 else 0.5
    if frac < KITCHEN_FRONT_MAX:
        return "front"
    if frac > KITCHEN_REAR_MIN:
        return "rear"
    return "middle"


# ---------- Distance ----------

# Weights chosen so that a one-unit difference in the single most important
# feature (bedroom count) dominates a single facing mismatch, which in turn
# dominates a single boolean amenity mismatch. Tune in retrieval tests.

_WEIGHTS = {
    "plot_area":       5.0,     # per (sqft / 1125) unit mismatch
    "facing":          2.0,     # mismatch (binary)
    "bedrooms":        4.0,     # per bed diff
    "bathrooms":       1.5,     # per bath diff
    "drawing":         1.0,
    "tv_lounge":       1.0,
    "car_porch":       2.0,
    "servant":         2.0,
    "sehan":           0.8,     # soft preference
    "kitchen_pos":     0.8,
}


def distance(brief_f: Features, plan_f: Features) -> float:
    d = 0.0
    # Plot area (normalised to 5 marla = 1125 sq ft).
    d += _WEIGHTS["plot_area"] * abs(
        brief_f.plot_area_sqft - plan_f.plot_area_sqft
    ) / 1125.0
    # Facing: exact match or not.
    d += _WEIGHTS["facing"] * (0.0 if brief_f.facing == plan_f.facing else 1.0)
    # Counts.
    d += _WEIGHTS["bedrooms"] * abs(brief_f.bedrooms - plan_f.bedrooms)
    d += _WEIGHTS["bathrooms"] * abs(brief_f.bathrooms - plan_f.bathrooms)
    # Boolean amenities.
    for attr, w_key in (
        ("has_drawing_room", "drawing"),
        ("has_tv_lounge", "tv_lounge"),
        ("has_car_porch", "car_porch"),
        ("has_servant_quarter", "servant"),
    ):
        d += _WEIGHTS[w_key] * (
            0.0 if getattr(brief_f, attr) == getattr(plan_f, attr) else 1.0
        )
    # Soft preferences that the brief may not supply (None = skip).
    if brief_f.has_sehan is not None and plan_f.has_sehan is not None:
        d += _WEIGHTS["sehan"] * (
            0.0 if brief_f.has_sehan == plan_f.has_sehan else 1.0
        )
    if brief_f.kitchen_position is not None and plan_f.kitchen_position is not None:
        d += _WEIGHTS["kitchen_pos"] * (
            0.0 if brief_f.kitchen_position == plan_f.kitchen_position else 1.0
        )
    return d
