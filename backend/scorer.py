"""
Scores jobs 0–100 based on relevance to the user's profile and search config.
Higher score = better match.
"""
import json
import re
from backend.models import Job, UserProfile, SearchConfig


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"\b\w+\b", text.lower()))


def score_job(job: Job, profile: UserProfile, config: SearchConfig) -> int:
    score = 0
    desc_tokens = _tokens(job.description + " " + job.title)

    # --- Title match (0–30 pts) ---
    titles: list[str] = json.loads(config.job_titles or "[]")
    for title in titles:
        if title.lower() in (job.title or "").lower():
            score += 30
            break
    else:
        # Partial word overlap with desired titles
        wanted = _tokens(" ".join(titles))
        overlap = wanted & desc_tokens
        score += min(15, len(overlap) * 3)

    # --- Keyword match (0–30 pts) ---
    keywords: list[str] = json.loads(profile.skills or "[]") + json.loads(config.keywords or "[]")
    if keywords:
        matched = sum(1 for kw in keywords if kw.lower() in desc_tokens)
        score += min(30, int(matched / max(len(keywords), 1) * 30))

    # --- Exclude keywords (–50 pts if found) ---
    excludes: list[str] = json.loads(config.exclude_keywords or "[]")
    for ex in excludes:
        if ex.lower() in desc_tokens:
            score -= 50
            break

    # --- Location match (0–20 pts) ---
    locations: list[str] = json.loads(config.locations or "[]")
    job_loc = (job.location or "").lower()
    for loc in locations:
        if loc.lower() == "remote" and "remote" in job_loc:
            score += 20
            break
        if loc.lower() in job_loc:
            score += 20
            break
    else:
        if "remote" in job_loc:
            score += 10

    # --- Remote filter penalty ---
    if config.remote_only and "remote" not in job_loc:
        score -= 30

    # --- Salary match (0–20 pts) ---
    if config.min_salary and job.salary_text:
        # Try to extract a number from salary_text
        nums = re.findall(r"\d[\d,]+", job.salary_text.replace(",", ""))
        if nums:
            max_sal = max(int(n.replace(",", "")) for n in nums)
            if max_sal >= config.min_salary:
                score += 20

    return max(0, min(100, score))
