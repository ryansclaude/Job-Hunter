"""
Greenhouse ATS scraper.
Greenhouse exposes a public JSON API: https://boards-api.greenhouse.io/v1/boards/{company}/jobs
We search a predefined list of companies + keywords.
"""
import httpx
from backend.scrapers.base import BaseScraper, RawJob

# Add more companies here. Users can also add them via config.
DEFAULT_COMPANIES = [
    "airbnb", "stripe", "notion", "figma", "rippling", "brex",
    "plaid", "chime", "robinhood", "coinbase", "databricks", "scale",
    "openai", "anthropic", "asana", "dropbox", "hubspot", "zendesk",
]


class GreenhouseScraper(BaseScraper):
    platform = "greenhouse"

    async def search(self, job_titles: list[str], locations: list[str], on_progress=None, companies: list[str] | None = None) -> list[RawJob]:
        results: list[RawJob] = []
        title_keywords = [t.lower() for t in job_titles]
        location_keywords = [l.lower() for l in locations]
        remote_ok = any("remote" in l.lower() for l in locations)
        company_list = companies if companies else DEFAULT_COMPANIES

        async with httpx.AsyncClient(timeout=15) as client:
            for i, company in enumerate(company_list):
                if on_progress:
                    on_progress(company=company, index=i, total=len(company_list))
                try:
                    jobs = await self.with_retry(
                        lambda c=company: self._fetch_company(client, c, title_keywords, location_keywords, remote_ok)
                    )
                    results.extend(jobs)
                    await self.random_delay()
                except Exception as e:
                    print(f"[Greenhouse] Error fetching {company}: {e}")

        return results

    async def _fetch_company(
        self,
        client: httpx.AsyncClient,
        company: str,
        title_keywords: list[str],
        location_keywords: list[str],
        remote_ok: bool,
    ) -> list[RawJob]:
        url = f"https://boards-api.greenhouse.io/v1/boards/{company}/jobs?content=true"
        resp = await client.get(url)
        if resp.status_code != 200:
            return []
        data = resp.json()
        jobs_data = data.get("jobs", [])
        results = []

        for j in jobs_data:
            title = j.get("title", "")
            location = j.get("location", {}).get("name", "")
            job_id = str(j.get("id", ""))
            job_url = j.get("absolute_url", "")
            description = j.get("content", "")  # HTML, we'll strip tags
            description = _strip_html(description)

            # Filter by title keyword
            if not any(kw in title.lower() for kw in title_keywords):
                continue
            # Filter by location
            loc_match = any(kw in location.lower() for kw in location_keywords)
            if not loc_match and remote_ok and "remote" not in location.lower():
                continue

            results.append(RawJob(
                platform="greenhouse",
                external_id=f"{company}_{job_id}",
                title=title,
                company=company.capitalize(),
                location=location,
                description=description,
                url=job_url,
            ))

        return results


def _strip_html(html: str) -> str:
    import re
    text = re.sub(r'<[^>]+>', ' ', html)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()
