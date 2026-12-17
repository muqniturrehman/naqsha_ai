"""Project CRUD backed by SQLite.

A project is a name + the latest plan snapshot.  Each save creates a
new PlanVersion row, so we have simple history.
"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...models.plan import Plan
from ..db import PlanVersion, Project, get_session, next_version_number
from ..errors import APIError
from ..schemas import (
    ProjectCreate,
    ProjectDetail,
    ProjectSummary,
    ProjectUpdate,
)

router = APIRouter(prefix="/projects", tags=["projects"])


def _summary(p: Project) -> ProjectSummary:
    return ProjectSummary(
        id=p.id, name=p.name,
        created_at=p.created_at, updated_at=p.updated_at,
        latest_version=p.latest.version if p.latest else 0,
        brief_text=p.brief_text,
    )


def _detail(p: Project) -> ProjectDetail:
    plan = Plan.model_validate(json.loads(p.latest.plan_json)) if p.latest else None
    return ProjectDetail(**_summary(p).model_dump(), plan=plan)


@router.post("", response_model=ProjectDetail, status_code=201,
             summary="Create a project (optionally with an initial plan)")
def create(req: ProjectCreate, s: Session = Depends(get_session)) -> ProjectDetail:
    p = Project(name=req.name, brief_text=req.brief_text)
    s.add(p)
    s.flush()
    if req.plan is not None:
        s.add(PlanVersion(project_id=p.id, version=1,
                          plan_json=req.plan.model_dump_json()))
    s.commit()
    s.refresh(p)
    return _detail(p)


@router.get("", response_model=list[ProjectSummary], summary="List projects")
def list_projects(s: Session = Depends(get_session)) -> list[ProjectSummary]:
    rows = s.scalars(select(Project).order_by(Project.updated_at.desc())).all()
    return [_summary(p) for p in rows]


@router.get("/{project_id}", response_model=ProjectDetail,
            summary="Fetch one project with its latest plan")
def get_project(project_id: int, s: Session = Depends(get_session)) -> ProjectDetail:
    p = s.get(Project, project_id)
    if p is None:
        raise APIError(code="project_not_found",
                       message=f"project {project_id} not found",
                       status_code=404)
    return _detail(p)


@router.put("/{project_id}", response_model=ProjectDetail,
            summary="Update a project's name/brief and/or push a new plan version")
def update_project(project_id: int, req: ProjectUpdate,
                   s: Session = Depends(get_session)) -> ProjectDetail:
    p = s.get(Project, project_id)
    if p is None:
        raise APIError(code="project_not_found",
                       message=f"project {project_id} not found",
                       status_code=404)
    if req.name is not None:
        p.name = req.name
    if req.brief_text is not None:
        p.brief_text = req.brief_text
    if req.plan is not None:
        s.add(PlanVersion(
            project_id=p.id, version=next_version_number(s, p.id),
            plan_json=req.plan.model_dump_json(),
        ))
    s.commit()
    s.refresh(p)
    return _detail(p)
