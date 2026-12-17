"""Single source of truth for unit conversions.

Internally the entire backend uses decimal feet.  This module converts to and
from the display units (ft-in strings, square feet, marla).

Marla size is configurable: Lahore's conventional 225 sq ft is the default,
but some private societies use 272.25 sq ft.  Pass `marla_size_sq_ft` to
override, or set `NAQSHA_MARLA_SQ_FT` in the environment.
"""
from __future__ import annotations

import re

from ..config import settings

# ---------- ft ↔ ft-in string ----------

_INCHES_PER_FOOT = 12


def ft_to_ft_in(ft: float, precision: int = 0) -> str:
    """Format decimal feet as e.g. ``12'-6"``.

    precision is decimal places for the inches part (0 = whole inches).
    Rounds correctly across the 12" boundary.
    """
    sign = "-" if ft < 0 else ""
    v = abs(ft)
    whole_ft = int(v)
    inches = round((v - whole_ft) * _INCHES_PER_FOOT, precision)
    if inches >= _INCHES_PER_FOOT:
        whole_ft += 1
        inches = 0
    if precision == 0:
        return f"{sign}{whole_ft}'-{int(inches)}\""
    return f"{sign}{whole_ft}'-{inches}\""


def ft_in_to_ft(s: str) -> float:
    """Parse a user-entered length into decimal feet.

    Accepts: ``12``, ``12-6``, ``12'-6"``, ``12'6"``, ``12 ft 6 in``, ``12 ft``.
    Negative values and nested fractions are not handled.
    """
    if s is None:
        raise ValueError("empty length string")
    t = s.strip()
    if not t:
        raise ValueError("empty length string")
    # Normalise: strip quotes, replace unit words with a dash separator.
    t = t.replace('"', "").replace("'", "-")
    t = re.sub(r"\s*ft\s*", "-", t, flags=re.IGNORECASE)
    t = re.sub(r"\s*in\s*", "", t, flags=re.IGNORECASE)
    t = re.sub(r"\s+", "", t)
    # Collapse repeated dashes (handle "12'-6\"" which becomes "12--6").
    t = re.sub(r"-+", "-", t).strip("-")
    if "-" in t:
        ft_part, in_part = t.split("-", 1)
        f = float(ft_part) if ft_part else 0.0
        i = float(in_part) if in_part else 0.0
        return f + i / _INCHES_PER_FOOT
    return float(t)


# ---------- sq-ft ↔ marla ----------

def sq_ft_to_marla(sq_ft: float, marla_size_sq_ft: float | None = None) -> float:
    m = marla_size_sq_ft if marla_size_sq_ft is not None else settings.marla_sq_ft
    return sq_ft / m


def marla_to_sq_ft(marla: float, marla_size_sq_ft: float | None = None) -> float:
    m = marla_size_sq_ft if marla_size_sq_ft is not None else settings.marla_sq_ft
    return marla * m


# ---------- Plot presets ----------

# Default plot dimensions used by the brief form.  Any width/depth is allowed;
# these are just the usual sizes in LDA jurisdiction.  Widths and depths are
# computed at the default 225 sq-ft marla (except 10 marla, which uses 35x65
# as the common dimension even though it slightly exceeds 2250 sq ft).
PLOT_PRESETS: dict[str, dict[str, float]] = {
    "5_marla":  {"width_ft": 25.0, "depth_ft": 45.0,  "marla": 5},
    "7_marla":  {"width_ft": 30.0, "depth_ft": 52.5,  "marla": 7},
    "10_marla": {"width_ft": 35.0, "depth_ft": 65.0,  "marla": 10},
    "1_kanal":  {"width_ft": 50.0, "depth_ft": 90.0,  "marla": 20},
}
