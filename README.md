# ClaudeMoney — Automated Job Hunter

A Python-based tool that searches LinkedIn, Indeed, Greenhouse, and Lever for
jobs matching your criteria, presents them in a web dashboard for review, and
automatically applies to the ones you approve.

---

## How It Works

1. **Scan** — scrapers run on a schedule (or on demand) and pull job listings
   from all enabled platforms
2. **Review** — jobs appear in the dashboard ranked by relevance score; you
   approve or skip each one
3. **Apply** — approved jobs are queued and auto-applied to using browser
   automation (Playwright)
4. **Track** — the Applications tab shows every submission with status and error
   logs

---

## Quick Start

```bash
cd ClaudeMoney
./start.sh
```

Then open **http://localhost:8000** in your browser.

`start.sh` will:

- Create a Python virtual environment (`.venv/`)
- Install all dependencies from `requirements.txt`
- Install the Playwright Chromium browser (first run only)
- Start the FastAPI server with hot-reload

---

## Setup Checklist

### 1. Fill in your profile

Go to the **Profile** tab and enter:

- Full name, email, phone, location
- LinkedIn URL and years of experience
- Skills (used for relevance scoring)
- Cover letter template — use `{company}` and `{role}` as placeholders
- Upload your resume PDF (drag & drop or click)

### 2. Configure search criteria

Go to the **Settings** tab and set:

- Job titles to search for (e.g. `Software Engineer`, `Backend Engineer`)
- Locations (e.g. `San Francisco, CA`, `Remote`)
- Required keywords and exclude keywords
- Minimum salary filter
- Which platforms to enable

You can also edit `config.yaml` directly for the same settings — DB values take
priority over the file at runtime.

### 3. LinkedIn login (one-time)

LinkedIn requires a real browser session. Before your first LinkedIn scan:

1. Open `config.yaml` and set `browser.headless: false`
2. Trigger a scan — a visible Chromium window will open
3. Log in to LinkedIn manually
4. The session is saved to `data/linkedin_session.json` automatically
5. Set `headless: true` again for future runs

---

## Dashboard

| Tab              | What it does                                                        |
| ---------------- | ------------------------------------------------------------------- |
| **Jobs**         | Browse found jobs, filter by platform/score/status, approve or skip |
| **Applications** | Track every application — status, date applied, error log           |
| **Profile**      | Your personal info and resume used for form filling                 |
| **Settings**     | Search criteria, platform toggles, salary filter                    |

**Topbar buttons:**

- **Scan Now** — immediately runs all enabled scrapers in the background
- **Apply Queue** — processes all approved jobs through the auto-apply engine

---

## Project Structure

```
ClaudeMoney/
├── start.sh                   # One-command launcher
├── requirements.txt           # Python dependencies
├── config.yaml                # Search criteria and app config
│
├── backend/
│   ├── main.py                # FastAPI app, APScheduler, scrape + apply runners
│   ├── config.py              # Loads config.yaml
│   ├── database.py            # SQLAlchemy async engine + session factory
│   ├── models.py              # ORM models (Job, Application, UserProfile, SearchConfig)
│   ├── scorer.py              # 0–100 job relevance scoring
│   │
│   ├── scrapers/
│   │   ├── base.py            # Abstract BaseScraper with random_delay()
│   │   ├── indeed.py          # Playwright-based Indeed scraper
│   │   ├── linkedin.py        # Playwright-based LinkedIn scraper (Easy Apply only)
│   │   ├── greenhouse.py      # Greenhouse public JSON API client
│   │   └── lever.py           # Lever public JSON API client
│   │
│   ├── appliers/
│   │   ├── base.py            # Abstract BaseApplier
│   │   ├── linkedin.py        # LinkedIn Easy Apply multi-step form automation
│   │   ├── indeed.py          # Indeed Apply form automation
│   │   ├── greenhouse.py      # Greenhouse standard form filler
│   │   └── lever.py           # Lever standard form filler
│   │
│   └── api/
│       ├── jobs.py            # GET /api/jobs, PATCH /api/jobs/{id}/status, stats
│       ├── applications.py    # GET /api/applications, PATCH notes
│       ├── profile.py         # GET/PUT /api/profile, POST /api/profile/resume
│       └── settings.py        # GET/PUT /api/settings
│
├── frontend/
│   ├── index.html             # Single-page dashboard (4 tabs)
│   └── static/
│       ├── app.js             # All UI logic — fetch calls, rendering, tag inputs
│       └── style.css          # Dark theme, components
│
└── data/                      # Auto-created at runtime
    ├── jobs.db                # SQLite database
    ├── resume.pdf             # Your uploaded resume
    └── linkedin_session.json  # Saved LinkedIn cookies
```

---

## Tech Stack

| Component          | Technology                        |
| ------------------ | --------------------------------- |
| Language           | Python 3.11+                      |
| Web framework      | FastAPI (async)                   |
| Browser automation | Playwright (Chromium)             |
| Database           | SQLite via SQLAlchemy (async)     |
| Job scheduling     | APScheduler                       |
| HTTP client        | httpx (for Greenhouse/Lever APIs) |
| Frontend           | Vanilla HTML/JS, no build step    |

---

## Database Schema

**`user_profile`** — your personal info and resume path

**`search_config`** — job titles, locations, keywords, salary filter, enabled
platforms

**`jobs`** — every job found, with platform, company, description, relevance
score, and review status (`new` → `approved` / `rejected`)

**`applications`** — one record per approved job, tracking apply status
(`queued` → `applying` → `applied` / `failed`) and error logs

Jobs are deduplicated by `(platform, external_id)` — the same listing will never
be stored twice.

---

## Relevance Scoring

The scorer (`backend/scorer.py`) rates each job 0–100:

| Signal                               | Points |
| ------------------------------------ | ------ |
| Job title matches desired titles     | +30    |
| Skills/keywords found in description | +30    |
| Location matches                     | +20    |
| Salary meets minimum                 | +20    |
| Exclude keyword found                | −50    |
| Remote filter violated               | −30    |

---

## API Endpoints

| Method  | Path                           | Description                                       |
| ------- | ------------------------------ | ------------------------------------------------- |
| `GET`   | `/api/jobs`                    | List jobs (filter by status, platform, min_score) |
| `PATCH` | `/api/jobs/{id}/status`        | Approve, reject, or reset a job                   |
| `GET`   | `/api/jobs/stats/summary`      | Counts by status for dashboard stats              |
| `GET`   | `/api/applications`            | All applications with job details                 |
| `PATCH` | `/api/applications/{id}/notes` | Add notes to an application                       |
| `GET`   | `/api/profile`                 | Get user profile                                  |
| `PUT`   | `/api/profile`                 | Update user profile                               |
| `POST`  | `/api/profile/resume`          | Upload resume PDF                                 |
| `GET`   | `/api/settings`                | Get search config                                 |
| `PUT`   | `/api/settings`                | Update search config                              |
| `GET`   | `/api/scrape/now`              | Trigger a scrape run immediately                  |
| `GET`   | `/api/apply/run`               | Run the apply queue immediately                   |
| `GET`   | `/api/status`                  | Last/next scrape times                            |

Full interactive docs: **http://localhost:8000/docs**

---

## Platform Notes

### Indeed & LinkedIn

Scraped using Playwright (real browser). Subject to anti-bot measures — the tool
uses random delays (2–8 seconds), persistent cookies, and realistic user agents
to reduce detection risk. CAPTCHA challenges will pause the scraper; check the
terminal output if a scan stalls.

### Greenhouse & Lever

Both platforms expose **public JSON APIs** — no scraping or browser needed. The
tool queries a built-in list of companies. To add more companies, edit the
`DEFAULT_COMPANIES` list in:

- `backend/scrapers/greenhouse.py`
- `backend/scrapers/lever.py`

---

## Configuration Reference (`config.yaml`)

```yaml
search:
    job_titles: ['Software Developer'] # What titles to search
    locations: ['Remote'] # Where to search
    keywords: ['Python'] # Must appear in listing (boosts score)
    exclude_keywords: ['10+ years'] # Skip listings with these
    min_salary: 120000 # 0 = no filter
    remote_only: false # true = skip non-remote
    platforms: [indeed, linkedin, greenhouse, lever]

scheduler:
    interval_hours: 4 # How often to auto-scan
    run_on_start: true # Scan immediately when server starts

browser:
    headless: true # false = show browser window (useful for LinkedIn login)
    delay_min: 2 # Random delay range in seconds between actions
    delay_max: 6

app:
    host: '127.0.0.1'
    port: 8000
    db_path: 'data/jobs.db'
```
