"""
Main FastAPI application entry point.
Includes:
- API routes (jobs, applications, profile, settings)
- APScheduler for periodic job searches
- Apply queue runner (background task)
- Static file serving for the frontend
"""
import json
import re
import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone, date
from pathlib import Path

from fastapi import FastAPI, BackgroundTasks, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError

from backend.database import init_db, SessionLocal
from backend.models import Job, Application, UserProfile, SearchConfig
from backend.scorer import score_job
from backend.experience import extract_min_experience
from backend.config import get_scheduler_config, get_search_config, get_app_config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()
_last_scrape: dict = {"time": None, "next": None}
_scrape_progress: dict = {
    "running": False,
    "platform": "",
    "company": "",
    "company_index": 0,
    "company_total": 0,
    "platform_index": 0,
    "platform_total": 0,
    "jobs_found": 0,
}


def _normalize(s: str) -> str:
    """Normalize a string for cross-platform job deduplication."""
    return re.sub(r'\s+', ' ', s.lower().strip())


_US_STATES = {
    "AL","AK","AZ","AR","CA","CO","CT","DE","FL","GA","HI","ID","IL","IN","IA",
    "KS","KY","LA","ME","MD","MA","MI","MN","MS","MO","MT","NE","NV","NH","NJ",
    "NM","NY","NC","ND","OH","OK","OR","PA","RI","SC","SD","TN","TX","UT","VT",
    "VA","WA","WV","WI","WY","DC",
}
_US_KEYWORDS = {"united states", "usa", "u.s.a", "u.s."}


def _is_us_location(location: str) -> bool:
    """Return True if the job location appears to be in the US."""
    if not location:
        return False
    loc = location.lower()
    if any(k in loc for k in _US_KEYWORDS):
        return True
    # Match ", XX" US state abbreviation at end of location string
    m = re.search(r',\s*([A-Z]{2})\s*$', location)
    if m and m.group(1) in _US_STATES:
        return True
    return False


# ---------------------------------------------------------------------------
# Scrape + save pipeline
# ---------------------------------------------------------------------------

async def run_scrapers():
    """Run all enabled scrapers and persist results to DB."""
    logger.info("Starting scrape run...")
    _last_scrape["time"] = datetime.now(timezone.utc).isoformat()

    async with SessionLocal() as db:
        # Load config from DB (overrides config.yaml at runtime)
        cfg_result = await db.execute(select(SearchConfig).limit(1))
        cfg = cfg_result.scalar_one_or_none()

        profile_result = await db.execute(select(UserProfile).limit(1))
        profile = profile_result.scalar_one_or_none()

        if not cfg:
            search_cfg = get_search_config()
            job_titles = search_cfg.get("job_titles", ["Software Engineer"])
            locations = search_cfg.get("locations", ["Remote"])
            platforms = search_cfg.get("platforms", ["indeed", "greenhouse", "lever"])
            location_scope = "any"
            target_companies = []
        else:
            job_titles = json.loads(cfg.job_titles or '["Software Engineer"]')
            locations = json.loads(cfg.locations or '["Remote"]')
            platforms = json.loads(cfg.platforms or '["indeed","greenhouse","lever"]')
            location_scope = cfg.location_scope or "any"
            target_companies = json.loads(cfg.target_companies or "[]")

    # Import scrapers dynamically based on enabled platforms
    scraper_map = {}
    if "indeed" in platforms:
        from backend.scrapers.indeed import IndeedScraper
        scraper_map["indeed"] = IndeedScraper()
    if "linkedin" in platforms:
        from backend.scrapers.linkedin import LinkedInScraper
        scraper_map["linkedin"] = LinkedInScraper()
    if "greenhouse" in platforms:
        from backend.scrapers.greenhouse import GreenhouseScraper
        scraper_map["greenhouse"] = GreenhouseScraper()
    if "lever" in platforms:
        from backend.scrapers.lever import LeverScraper
        scraper_map["lever"] = LeverScraper()

    all_raw_jobs = []
    platform_list = list(scraper_map.keys())
    _scrape_progress.update(running=True, platform_total=len(platform_list), jobs_found=0)
    try:
        for pi, (platform, scraper) in enumerate(scraper_map.items()):
            _scrape_progress.update(platform=platform, platform_index=pi + 1,
                                    company="", company_index=0, company_total=0)
            def on_progress(company, index, total):
                _scrape_progress.update(company=company, company_index=index + 1,
                                        company_total=total)
            try:
                kwargs = {"on_progress": on_progress}
                if platform in ("greenhouse", "lever") and target_companies:
                    kwargs["companies"] = target_companies
                jobs = await scraper.search(job_titles, locations, **kwargs)
                logger.info(f"[{platform}] Found {len(jobs)} jobs")
                _scrape_progress["jobs_found"] += len(jobs)
                all_raw_jobs.extend(jobs)
            except Exception as e:
                logger.error(f"[{platform}] Scraper error: {e}")

    finally:
        _scrape_progress.update(running=False, platform="", company="",
                                company_index=0, company_total=0)

    # Apply location scope filter
    if location_scope == "us_only":
        before = len(all_raw_jobs)
        all_raw_jobs = [j for j in all_raw_jobs if _is_us_location(j.location) or "remote" in j.location.lower()]
        logger.info(f"Location scope 'us_only': filtered {before - len(all_raw_jobs)} non-US jobs")
    elif location_scope == "international":
        before = len(all_raw_jobs)
        all_raw_jobs = [j for j in all_raw_jobs if not _is_us_location(j.location)]
        logger.info(f"Location scope 'international': filtered {before - len(all_raw_jobs)} US jobs")

    # Cross-platform deduplication: keep first occurrence of (company, title) pairs
    seen_key: set = set()
    deduped: list = []
    for raw in all_raw_jobs:
        key = (_normalize(raw.company), _normalize(raw.title))
        if key not in seen_key:
            seen_key.add(key)
            deduped.append(raw)
        else:
            logger.debug(f"Cross-platform duplicate skipped: {raw.title} @ {raw.company}")
    all_raw_jobs = deduped

    # Persist to DB
    async with SessionLocal() as db:
        cfg_result = await db.execute(select(SearchConfig).limit(1))
        cfg = cfg_result.scalar_one_or_none()
        profile_result = await db.execute(select(UserProfile).limit(1))
        profile = profile_result.scalar_one_or_none()

        saved = 0
        for raw in all_raw_jobs:
            # Skip if a job with the same (company, title) already exists in DB from any platform
            existing = await db.execute(
                select(Job).where(
                    func.lower(Job.company) == raw.company.lower(),
                    func.lower(Job.title) == raw.title.lower(),
                ).limit(1)
            )
            if existing.scalar_one_or_none():
                continue

            job = Job(
                platform=raw.platform,
                external_id=raw.external_id,
                title=raw.title,
                company=raw.company,
                location=raw.location,
                description=raw.description,
                salary_text=raw.salary_text,
                url=raw.url,
                score=score_job(raw, profile, cfg) if profile and cfg else 50,
                status="new",
                found_at=datetime.utcnow(),
                min_experience=extract_min_experience(raw.description),
            )
            try:
                async with db.begin_nested():
                    db.add(job)
                    await db.flush()
                saved += 1
            except IntegrityError:
                pass  # Savepoint rolled back; outer transaction intact

        await db.commit()
        logger.info(f"Saved {saved} new jobs to database.")

    _last_scrape["time"] = datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Apply queue runner
# ---------------------------------------------------------------------------

async def run_apply_queue():
    """Process all queued applications (jobs approved by user)."""
    from backend.appliers.linkedin import LinkedInApplier
    from backend.appliers.indeed import IndeedApplier
    from backend.appliers.greenhouse import GreenhouseApplier
    from backend.appliers.lever import LeverApplier

    applier_map = {
        "linkedin": LinkedInApplier(),
        "indeed": IndeedApplier(),
        "greenhouse": GreenhouseApplier(),
        "lever": LeverApplier(),
    }

    app_cfg = get_app_config()
    max_daily = app_cfg.get("max_daily_applications", 10)

    async with SessionLocal() as db:
        result = await db.execute(
            select(Application).where(Application.status == "queued")
        )
        pending = result.scalars().all()

        profile_result = await db.execute(select(UserProfile).limit(1))
        profile = profile_result.scalar_one_or_none()

        if not profile:
            logger.warning("No user profile found — cannot apply.")
            return

        # Count how many applications were successfully submitted today
        today_start = datetime.combine(date.today(), datetime.min.time())
        today_count_result = await db.execute(
            select(func.count(Application.id)).where(
                Application.status == "applied",
                Application.applied_at >= today_start,
            )
        )
        today_count = today_count_result.scalar() or 0

        for app in pending:
            if max_daily > 0 and today_count >= max_daily:
                logger.warning(f"Daily application cap ({max_daily}) reached. Stopping apply queue.")
                break

            job_result = await db.execute(select(Job).where(Job.id == app.job_id))
            job = job_result.scalar_one_or_none()
            if not job:
                continue

            applier = applier_map.get(job.platform)
            if not applier:
                app.status = "failed"
                app.error_log = f"No applier for platform: {job.platform}"
                await db.commit()
                continue

            app.status = "applying"
            await db.commit()

            logger.info(f"Applying to: {job.title} @ {job.company} ({job.platform})")
            success, msg = await applier.apply(job, profile)

            if success:
                app.status = "applied"
                app.applied_at = datetime.utcnow()
                app.error_log = ""
                today_count += 1
            else:
                app.status = "failed"
                app.error_log = msg

            await db.commit()
            logger.info(f"  → {'✓ Applied' if success else '✗ Failed'}: {msg}")


# ---------------------------------------------------------------------------
# Lifespan (startup / shutdown)
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()

    sched_cfg = get_scheduler_config()
    interval_hours = sched_cfg.get("interval_hours", 4)

    scheduler.add_job(run_scrapers, "interval", hours=interval_hours, id="scraper")
    scheduler.start()

    if sched_cfg.get("run_on_start", True):
        asyncio.create_task(run_scrapers())

    yield

    scheduler.shutdown()


# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = FastAPI(title="ClaudeMoney Job Hunter", lifespan=lifespan)


# ---------------------------------------------------------------------------
# API key middleware
# ---------------------------------------------------------------------------

@app.middleware("http")
async def api_key_middleware(request: Request, call_next):
    """Enforce X-API-Key header on all /api/ routes when api_key is configured."""
    path = request.url.path
    # Bootstrap endpoint and non-API routes are always open
    if not path.startswith("/api/") or path == "/api/bootstrap":
        return await call_next(request)

    configured_key = get_app_config().get("api_key", "")
    if configured_key:
        provided = request.headers.get("X-API-Key", "")
        if provided != configured_key:
            return JSONResponse(
                status_code=401,
                content={"detail": "Invalid or missing API key. Set X-API-Key header."},
            )

    return await call_next(request)


# API routes
from backend.api import jobs, applications, profile, settings  # noqa: E402
app.include_router(jobs.router, prefix="/api")
app.include_router(applications.router, prefix="/api")
app.include_router(profile.router, prefix="/api")
app.include_router(settings.router, prefix="/api")


@app.get("/api/bootstrap")
async def bootstrap():
    """Returns config the frontend needs on load (API key for auth)."""
    return {"api_key": get_app_config().get("api_key", "")}


@app.get("/api/scrape/progress")
async def scrape_progress():
    """Return current scrape progress."""
    return _scrape_progress


@app.get("/api/scrape/now")
async def trigger_scrape(background_tasks: BackgroundTasks):
    """Manually trigger a scrape run."""
    background_tasks.add_task(run_scrapers)
    return {"message": "Scrape started in background."}


@app.get("/api/apply/run")
async def trigger_apply(background_tasks: BackgroundTasks):
    """Manually trigger the apply queue runner."""
    background_tasks.add_task(run_apply_queue)
    return {"message": "Apply queue runner started in background."}


@app.get("/api/status")
async def status():
    """Return scheduler status."""
    job = scheduler.get_job("scraper")
    next_run = job.next_run_time.isoformat() if job and job.next_run_time else None
    return {
        "last_scrape": _last_scrape.get("time"),
        "next_scrape": next_run,
    }


# Serve frontend
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR / "static")), name="static")


@app.get("/")
async def index():
    return FileResponse(str(FRONTEND_DIR / "index.html"))
