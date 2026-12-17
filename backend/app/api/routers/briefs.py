"""POST /briefs/parse — text to structured brief."""
from __future__ import annotations

from fastapi import APIRouter, Depends

from ...ai.brief import parse_brief
from ...ai.llm import LLM
from ..deps import get_llm
from ..errors import APIError
from ..schemas import ParseBriefRequest, ParseBriefResponse

router = APIRouter(prefix="/briefs", tags=["briefs"])


@router.post("/parse", response_model=ParseBriefResponse,
             summary="Parse a natural-language brief into a structured Brief")
def parse(req: ParseBriefRequest, llm: LLM = Depends(get_llm)) -> ParseBriefResponse:
    try:
        result = parse_brief(req.text, llm)
    except ValueError as e:
        raise APIError(
            code="brief_parse_failed",
            message="brief could not be parsed into the schema",
            status_code=422,
            details={"reason": str(e)[:400]},
        ) from e
    return ParseBriefResponse(
        brief=result.brief,
        missing_fields=result.missing_fields,
        raw_llm_text=result.raw_llm_text or None,
    )
