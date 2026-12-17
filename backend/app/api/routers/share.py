"""Read-only share links on top of the projects DB.

POST /projects/{id}/share pins the project's latest plan version behind a
random token; GET /share/{token} returns that snapshot (plan + fresh
compliance report + area schedule).  There is no write endpoint for a
token, so a shared link can never modify the project.
"""
from __future__ import annotations

import json
import secrets
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...engine import check_plan
from ...estimate import AreaSchedule, area_schedule
from ...models.compliance import ComplianceReport
from ...models.plan import Plan
from ..db import PlanVersion, Project, ShareLink, get_session
from ..errors import APIError

router = APIRouter(tags=["share"])


class ShareCreated(BaseModel):
    token: str
    project_id: int
    version: int
    path: str


class SharedPlan(BaseModel):
    token: str
    project_name: str
    version: int
    shared_at: datetime
    brief_text: str | None = None
    plan: Plan
    report: ComplianceReport
    schedule: AreaSchedule
    read_only: bool = True


@router.post("/projects/{project_id}/share", response_model=ShareCreated,
             status_code=201, summary="Create a read-only share link for a project")
def create_share(project_id: int, s: Session = Depends(get_session)) -> ShareCreated:
    p = s.get(Project, project_id)
    if p is None:
        raise APIError(code="project_not_found",
                       message=f"project {project_id} not found", status_code=404)
    if p.latest is None:
        raise APIError(code="project_empty",
                       message="save a plan before sharing", status_code=400)
    version = p.latest.version
    existing = s.scalars(select(ShareLink).where(
        ShareLink.project_id == project_id, ShareLink.version == version)).first()
    link = existing or ShareLink(token=secrets.token_urlsafe(12),
                                 project_id=project_id, version=version)
    if existing is None:
        s.add(link)
        s.commit()
    return ShareCreated(token=link.token, project_id=project_id, version=version,
                        path=f"/?share={link.token}")


@router.get("/share/{token}", response_model=SharedPlan,
            summary="Fetch a read-only shared plan")
def get_share(token: str, s: Session = Depends(get_session)) -> SharedPlan:
    link = s.scalars(select(ShareLink).where(ShareLink.token == token)).first()
    if link is None:
        raise APIError(code="share_not_found",
                       message="this share link does not exist", status_code=404)
    pv = s.scalars(select(PlanVersion).where(
        PlanVersion.project_id == link.project_id,
        PlanVersion.version == link.version)).first()
    project = s.get(Project, link.project_id)
    if pv is None or project is None:
        raise APIError(code="share_not_found",
                       message="the shared plan was deleted", status_code=404)
    plan = Plan.model_validate(json.loads(pv.plan_json))
    return SharedPlan(
        token=token, project_name=project.name, version=link.version,
        shared_at=link.created_at, brief_text=project.brief_text,
        plan=plan, report=check_plan(plan), schedule=area_schedule(plan),
    )
