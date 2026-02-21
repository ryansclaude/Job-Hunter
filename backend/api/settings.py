import json
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backend.database import get_db
from backend.models import SearchConfig

router = APIRouter(prefix="/settings", tags=["settings"])


class SearchConfigIn(BaseModel):
    job_titles: list[str] = ["Software Engineer"]
    locations: list[str] = ["Remote"]
    keywords: list[str] = []
    exclude_keywords: list[str] = []
    min_salary: int = 0
    remote_only: bool = False
    platforms: list[str] = ["indeed", "linkedin", "greenhouse", "lever"]
    location_scope: str = "any"       # "any" | "us_only" | "international"
    target_companies: list[str] = []  # if non-empty, Greenhouse/Lever only query these


class SearchConfigOut(SearchConfigIn):
    id: int

    class Config:
        from_attributes = True


async def _get_or_create_config(db: AsyncSession) -> SearchConfig:
    result = await db.execute(select(SearchConfig).limit(1))
    cfg = result.scalar_one_or_none()
    if not cfg:
        cfg = SearchConfig()
        db.add(cfg)
        await db.commit()
        await db.refresh(cfg)
    return cfg


def _serialize(cfg: SearchConfig) -> dict:
    return {
        "id": cfg.id,
        "job_titles": json.loads(cfg.job_titles or "[]"),
        "locations": json.loads(cfg.locations or "[]"),
        "keywords": json.loads(cfg.keywords or "[]"),
        "exclude_keywords": json.loads(cfg.exclude_keywords or "[]"),
        "min_salary": cfg.min_salary,
        "remote_only": cfg.remote_only,
        "platforms": json.loads(cfg.platforms or "[]"),
        "location_scope": cfg.location_scope or "any",
        "target_companies": json.loads(cfg.target_companies or "[]"),
    }


@router.get("", response_model=SearchConfigOut)
async def get_settings(db: AsyncSession = Depends(get_db)):
    cfg = await _get_or_create_config(db)
    return _serialize(cfg)


@router.put("", response_model=SearchConfigOut)
async def update_settings(data: SearchConfigIn, db: AsyncSession = Depends(get_db)):
    cfg = await _get_or_create_config(db)
    cfg.job_titles = json.dumps(data.job_titles)
    cfg.locations = json.dumps(data.locations)
    cfg.keywords = json.dumps(data.keywords)
    cfg.exclude_keywords = json.dumps(data.exclude_keywords)
    cfg.min_salary = data.min_salary
    cfg.remote_only = data.remote_only
    cfg.platforms = json.dumps(data.platforms)
    cfg.location_scope = data.location_scope
    cfg.target_companies = json.dumps(data.target_companies)
    await db.commit()
    return _serialize(cfg)
