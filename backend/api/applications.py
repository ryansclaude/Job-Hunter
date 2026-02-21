from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from backend.database import get_db
from backend.models import Application, Job

router = APIRouter(prefix="/applications", tags=["applications"])


class NoteUpdate(BaseModel):
    notes: str


@router.get("")
async def list_applications(db: AsyncSession = Depends(get_db)):
    stmt = (
        select(Application)
        .join(Job, Application.job_id == Job.id)
        .order_by(desc(Application.id))
    )
    result = await db.execute(stmt)
    apps = result.scalars().all()
    out = []
    for a in apps:
        out.append({
            "id": a.id,
            "job_id": a.job_id,
            "status": a.status,
            "applied_at": a.applied_at.isoformat() if a.applied_at else None,
            "error_log": a.error_log,
            "notes": a.notes,
            "job_title": a.job.title if a.job else "",
            "company": a.job.company if a.job else "",
            "platform": a.job.platform if a.job else "",
            "url": a.job.url if a.job else "",
        })
    return out


@router.patch("/{app_id}/notes")
async def update_notes(app_id: int, body: NoteUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Application).where(Application.id == app_id))
    app = result.scalar_one_or_none()
    if not app:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Application not found")
    app.notes = body.notes
    await db.commit()
    return {"ok": True}
