"""GET /library and GET /library/{id} — browse the team-drawn library."""
from __future__ import annotations

from fastapi import APIRouter

from ...library.retrieval import load_library
from ..errors import APIError
from ..schemas import LibraryItem, LibraryItemFull

router = APIRouter(prefix="/library", tags=["library"])


def _item_summary(lp) -> LibraryItem:
    rooms = [r for f in lp.plan.floors for r in f.rooms]
    beds = sum(1 for r in rooms if r.type.value in ("bedroom", "master_bedroom"))
    baths = sum(1 for r in rooms if r.type.value in ("bathroom", "attached_bath"))
    return LibraryItem(
        id=lp.path.stem,
        name=lp.plan.meta.brief.raw_text or lp.path.stem,
        facing=lp.plan.plot.facing.value,
        bedrooms=beds,
        bathrooms=baths,
        note=lp.plan.meta.note,
    )


@router.get("", response_model=list[LibraryItem],
            summary="List every team-drawn library plan (summary)")
def list_library() -> list[LibraryItem]:
    return [_item_summary(lp) for lp in load_library()]


@router.get("/{plan_id}", response_model=LibraryItemFull,
            summary="Fetch a single library plan by id (filename stem)")
def get_library_item(plan_id: str) -> LibraryItemFull:
    for lp in load_library():
        if lp.path.stem == plan_id:
            return LibraryItemFull(id=plan_id, name=plan_id, plan=lp.plan)
    raise APIError(code="library_not_found",
                   message=f"no library plan with id {plan_id!r}",
                   status_code=404)
