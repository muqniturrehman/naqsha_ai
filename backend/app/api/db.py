"""SQLAlchemy models + session factory for projects + plan versions.

A `Project` carries a name and a brief; each `PlanVersion` stores one
JSON snapshot of the plan.  No auth yet — projects are local-only.
"""
from __future__ import annotations

import os
from collections.abc import Iterator
from datetime import UTC, datetime

from sqlalchemy import ForeignKey, Integer, String, Text, create_engine, select
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    Session,
    mapped_column,
    relationship,
    sessionmaker,
)

DEFAULT_DB_URL = os.getenv("NAQSHA_DB_URL", "sqlite:///./naqsha.db")


def _utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    brief_text: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        default=_utcnow, onupdate=_utcnow,
    )
    versions: Mapped[list[PlanVersion]] = relationship(
        back_populates="project", cascade="all, delete-orphan",
        order_by="PlanVersion.version.desc()",
    )

    @property
    def latest(self) -> PlanVersion | None:
        return self.versions[0] if self.versions else None


class PlanVersion(Base):
    __tablename__ = "plan_versions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    version: Mapped[int] = mapped_column(Integer)
    plan_json: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=_utcnow)
    project: Mapped[Project] = relationship(back_populates="versions")


class ShareLink(Base):
    """Read-only share link: an unguessable token pinned to one plan version."""
    __tablename__ = "share_links"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    token: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"))
    version: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(default=_utcnow)


# Engine + session factory are built lazily so tests can switch the URL.

_engine = None
_SessionLocal: sessionmaker[Session] | None = None


def init_engine(url: str = DEFAULT_DB_URL) -> None:
    global _engine, _SessionLocal
    # check_same_thread=False allows SQLite use from FastAPI's threadpool.
    kwargs: dict = {}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    _engine = create_engine(url, future=True, **kwargs)
    _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False,
                                 future=True)
    Base.metadata.create_all(_engine)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: yields a scoped session."""
    if _SessionLocal is None:
        init_engine()
    assert _SessionLocal is not None
    session = _SessionLocal()
    try:
        yield session
    finally:
        session.close()


def next_version_number(session: Session, project_id: int) -> int:
    stmt = select(PlanVersion.version).where(PlanVersion.project_id == project_id)
    existing = sorted(session.scalars(stmt).all(), reverse=True)
    return (existing[0] + 1) if existing else 1
