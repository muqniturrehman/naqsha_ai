"""Indicative PKR construction cost + grey-structure material take-off.

All numbers come from `rates_lahore.yaml`; the caller may override the
per-sq-ft rate.  Output is an *indication* for a pre-design conversation,
never a BOQ.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel

from ..geometry.shapes import covered_area
from ..models.plan import Plan

RATES_PATH = Path(__file__).with_name("rates_lahore.yaml")
Tier = Literal["economy", "standard", "premium"]


@lru_cache(maxsize=1)
def load_rates() -> dict:
    return yaml.safe_load(RATES_PATH.read_text(encoding="utf-8"))


class MaterialLine(BaseModel):
    key: str
    label: str
    unit: str
    qty: float
    unit_price: float
    cost: float


class TierOption(BaseModel):
    key: str
    label: str
    rate_per_sqft: float
    note: str


class CostEstimate(BaseModel):
    currency: str
    as_of: str
    city: str
    tier: str
    tiers: list[TierOption]
    costed_area_sqft: float
    rate_per_sqft: float
    rate_is_custom: bool
    total: float
    materials: list[MaterialLine]
    materials_total: float
    labour_per_sqft: float
    labour_total: float
    grey_structure_total: float
    finishing_and_services: float
    disclaimer: str


def costed_area(plan: Plan) -> float:
    excluded = tuple(load_rates().get("uncovered_types", ["lawn", "open_courtyard"]))
    return sum(covered_area(plan, floor_index=f.index, excluded_types=excluded)
               for f in plan.floors)


def estimate_cost(plan: Plan, tier: Tier = "standard",
                  rate_per_sqft: float | None = None) -> CostEstimate:
    rates = load_rates()
    tiers = rates["tiers"]
    t = tiers[tier]
    area = costed_area(plan)
    rate = float(rate_per_sqft) if rate_per_sqft and rate_per_sqft > 0 else float(t["rate_per_sqft"])
    mats = []
    for m in rates["materials"]:
        qty = area * float(m["qty_per_sqft"])
        mats.append(MaterialLine(
            key=m["key"], label=m["label"], unit=m["unit"],
            qty=round(qty), unit_price=float(m["unit_price"]),
            cost=round(qty * float(m["unit_price"])),
        ))
    mat_total = sum(m.cost for m in mats)
    labour_rate = float(t["labour_per_sqft"])
    labour = round(area * labour_rate)
    total = round(area * rate)
    grey = mat_total + labour
    return CostEstimate(
        currency=rates.get("currency", "PKR"), as_of=str(rates.get("as_of", "")),
        city=rates.get("city", ""), tier=tier,
        tiers=[TierOption(key=k, label=v["label"], rate_per_sqft=float(v["rate_per_sqft"]),
                          note=v.get("note", "")) for k, v in tiers.items()],
        costed_area_sqft=round(area, 1), rate_per_sqft=rate,
        rate_is_custom=rate != float(t["rate_per_sqft"]),
        total=total, materials=mats, materials_total=mat_total,
        labour_per_sqft=labour_rate, labour_total=labour,
        grey_structure_total=grey,
        finishing_and_services=max(0, total - grey),
        disclaimer=("Indicative Lahore estimate for a pre-design conversation "
                    f"(rates as of {rates.get('as_of', '')}); not a BOQ or quotation. "
                    "Built-up area includes the roofed car porch and excludes open sehan and lawn."),
    )
