import json
from typing import Optional
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, or_, func
from backend.database import get_db
from backend.models import Job, Application

router = APIRouter(prefix="/jobs", tags=["jobs"])


class JobOut(BaseModel):
    id: int
    platform: str
    external_id: str
    title: str
    company: str
    location: str
    description: str
    salary_text: str
    url: str
    score: int
    status: str
    found_at: str
    application_status: Optional[str] = None

    class Config:
        from_attributes = True


class StatusUpdate(BaseModel):
    status: str  # approved | rejected | new


def _job_to_dict(job: Job) -> dict:
    app_status = job.application.status if job.application else None
    return {
        "id": job.id,
        "platform": job.platform,
        "external_id": job.external_id,
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "description": job.description,
        "salary_text": job.salary_text,
        "url": job.url,
        "score": job.score,
        "status": job.status,
        "found_at": job.found_at.isoformat() if job.found_at else "",
        "application_status": app_status,
        "min_experience": job.min_experience,
    }


@router.get("")
async def list_jobs(
    status: Optional[str] = Query(None),
    platform: Optional[str] = Query(None),
    min_score: int = Query(0),
    location: Optional[str] = Query(None),
    keywords: Optional[str] = Query(None),
    max_experience: Optional[int] = Query(None),
    limit: int = Query(50),
    offset: int = Query(0),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Job).order_by(desc(Job.score), desc(Job.found_at))
    if status:
        stmt = stmt.where(Job.status == status)
    if platform:
        stmt = stmt.where(Job.platform == platform)
    if min_score:
        stmt = stmt.where(Job.score >= min_score)
    if location:
        stmt = stmt.where(func.lower(Job.location).contains(location.lower()))
    if keywords:
        kw = keywords.lower()
        stmt = stmt.where(or_(
            func.lower(Job.title).contains(kw),
            func.lower(Job.description).contains(kw),
        ))
    if max_experience is not None:
        stmt = stmt.where(or_(
            Job.min_experience == None,          # noqa: E711
            Job.min_experience <= max_experience,
        ))
    stmt = stmt.offset(offset).limit(limit)
    result = await db.execute(stmt)
    jobs = result.scalars().all()
    return [_job_to_dict(j) for j in jobs]


@router.get("/{job_id}")
async def get_job(job_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Job).where(Job.id == job_id))
    job = result.scalar_one_or_none()
    if not job:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Job not found")
    return _job_to_dict(job)


@router.patch("/{job_id}/status")
async def update_job_status(job_id: int, body: StatusUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Job).where(Job.id == job_id))
    job = result.scalar_one_or_none()
    if not job:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Job not found")

    job.status = body.status

    # When approved, create an Application record (queued for auto-apply)
    if body.status == "approved" and not job.application:
        app = Application(job_id=job.id, status="queued")
        db.add(app)

    await db.commit()
    return {"ok": True, "status": body.status}


@router.get("/stats/summary")
async def stats(db: AsyncSession = Depends(get_db)):
    from sqlalchemy import func
    result = await db.execute(
        select(Job.status, func.count(Job.id)).group_by(Job.status)
    )
    counts = {row[0]: row[1] for row in result.all()}
    app_result = await db.execute(
        select(Application.status, func.count(Application.id)).group_by(Application.status)
    )
    app_counts = {row[0]: row[1] for row in app_result.all()}
    return {"jobs": counts, "applications": app_counts}
