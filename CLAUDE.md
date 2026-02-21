# CLAUDE.md — Agent Instructions for ClaudeMoney

This file is auto-loaded by Claude Code for any agent working in this directory.

## What This Project Is

A Python automated job hunter. It scrapes LinkedIn, Indeed, Greenhouse, and Lever for jobs, scores them by relevance, presents them in a web dashboard for user review, and auto-applies to approved jobs using Playwright browser automation.

## How to Run

```bash
./start.sh          # installs deps, launches FastAPI at http://localhost:8000
```

Or manually:
```bash
source .venv/bin/activate
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

## Key Entry Points

| File | Role |
|---|---|
| `backend/main.py` | FastAPI app, scheduler, scrape runner, apply queue runner |
| `backend/models.py` | All ORM models (Job, Application, UserProfile, SearchConfig) |
| `backend/scorer.py` | 0–100 job relevance scoring logic |
| `backend/scrapers/` | One file per platform (indeed, linkedin, greenhouse, lever) |
| `backend/appliers/` | One file per platform — Playwright form automation |
| `backend/api/` | REST endpoints (jobs, applications, profile, settings) |
| `frontend/index.html` | Single-page dashboard — 4 tabs |
| `frontend/static/app.js` | All frontend JS — fetch calls, rendering, tag inputs |
| `config.yaml` | User-editable search criteria and app config |

## Architecture

```
config.yaml / DB SearchConfig
        ↓
APScheduler (every N hours) → run_scrapers()
        ↓
Scrapers (Indeed/LinkedIn: Playwright | Greenhouse/Lever: HTTP JSON API)
        ↓
Jobs saved to SQLite with relevance score
        ↓
Dashboard: user approves jobs → Application record created (status=queued)
        ↓
run_apply_queue() → Appliers fill + submit forms via Playwright
        ↓
Application status updated (applied / failed)
```

## Database

SQLite at `data/jobs.db`. Models:
- `user_profile` — name, email, phone, location, skills (JSON), resume_path, cover_letter_template
- `search_config` — job_titles (JSON), locations (JSON), keywords (JSON), exclude_keywords (JSON), min_salary, remote_only, platforms (JSON)
- `jobs` — platform, external_id, title, company, location, description, salary_text, url, score, status, found_at. UNIQUE on (platform, external_id)
- `applications` — job_id FK, status (queued→applying→applied/failed), applied_at, error_log, notes

## Known Issues & Fixes

### greenlet / Python 3.14 incompatibility
- **Never pin `greenlet` explicitly** — it's a transitive dep owned by playwright
- Use `playwright>=1.58.0` — earlier versions require `greenlet==3.0.3` which has no Python 3.14 wheel
- `greenlet>=3.2.0` is required for Python 3.14 prebuilt wheels

### LinkedIn session
- LinkedIn requires a one-time manual login
- Set `browser.headless: false` in `config.yaml` for first run
- Session saved to `data/linkedin_session.json` automatically

## Adding More Companies (Greenhouse / Lever)

Edit `DEFAULT_COMPANIES` list in:
- `backend/scrapers/greenhouse.py`
- `backend/scrapers/lever.py`

These use public JSON APIs — no scraping needed.

## API Reference (quick)

- `GET /api/jobs?status=new&platform=indeed&min_score=50` — list jobs
- `PATCH /api/jobs/{id}/status` body `{"status": "approved"}` — approve/reject
- `GET /api/scrape/now` — trigger scrape
- `GET /api/apply/run` — run apply queue
- `GET /api/status` — last/next scrape time
- `GET /api/profile`, `PUT /api/profile` — user profile
- `POST /api/profile/resume` — upload PDF resume
- `GET /api/settings`, `PUT /api/settings` — search config
- Full docs at `http://localhost:8000/docs`

## Stack

- Python 3.14+
- FastAPI + uvicorn (async)
- SQLAlchemy 2.x async + aiosqlite
- Playwright (Chromium)
- APScheduler
- httpx (Greenhouse/Lever API calls)
- Vanilla JS frontend (no build step)
