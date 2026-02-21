import json
import os
import shutil
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.database import get_db
from backend.models import UserProfile

router = APIRouter(prefix="/profile", tags=["profile"])

RESUME_DIR = "data"


class ProfileIn(BaseModel):
    name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    linkedin_url: str = ""
    skills: list[str] = []
    years_experience: int = 0
    cover_letter_template: str = ""


class ProfileOut(ProfileIn):
    id: int
    resume_path: str = ""

    class Config:
        from_attributes = True


async def _get_or_create_profile(db: AsyncSession) -> UserProfile:
    result = await db.execute(select(UserProfile).limit(1))
    profile = result.scalar_one_or_none()
    if not profile:
        profile = UserProfile()
        db.add(profile)
        await db.commit()
        await db.refresh(profile)
    return profile


@router.get("", response_model=ProfileOut)
async def get_profile(db: AsyncSession = Depends(get_db)):
    profile = await _get_or_create_profile(db)
    profile.skills = json.loads(profile.skills or "[]")
    return profile


@router.put("", response_model=ProfileOut)
async def update_profile(data: ProfileIn, db: AsyncSession = Depends(get_db)):
    profile = await _get_or_create_profile(db)
    profile.name = data.name
    profile.email = data.email
    profile.phone = data.phone
    profile.location = data.location
    profile.linkedin_url = data.linkedin_url
    profile.skills = json.dumps(data.skills)
    profile.years_experience = data.years_experience
    profile.cover_letter_template = data.cover_letter_template
    await db.commit()
    await db.refresh(profile)
    profile.skills = json.loads(profile.skills)
    return profile


@router.post("/resume")
async def upload_resume(file: UploadFile = File(...), db: AsyncSession = Depends(get_db)):
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")
    os.makedirs(RESUME_DIR, exist_ok=True)
    dest = os.path.join(RESUME_DIR, "resume.pdf")
    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f)
    profile = await _get_or_create_profile(db)
    profile.resume_path = dest
    await db.commit()
    return {"message": "Resume uploaded successfully.", "path": dest}
