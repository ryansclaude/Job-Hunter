"""
Lever ATS scraper.
Lever exposes a public JSON API: https://api.lever.co/v0/postings/{company}?mode=json
"""
import httpx
from backend.scrapers.base import BaseScraper, RawJob

DEFAULT_COMPANIES = [
    "netflix", "twitter", "spotify", "lyft", "shopify", "atlassian",
    "canva", "intercom", "segment", "amplitude", "mixpanel", "retool",
    "vercel", "linear", "loom", "miro", "notion", "airtable",
]


class LeverScraper(BaseScraper):
    platform = "lever"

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
                    print(f"[Lever] Error fetching {company}: {e}")

        return results

    async def _fetch_company(
        self,
        client: httpx.AsyncClient,
        company: str,
        title_keywords: list[str],
        location_keywords: list[str],
        remote_ok: bool,
    ) -> list[RawJob]:
        url = f"https://api.lever.co/v0/postings/{company}?mode=json"
        resp = await client.get(url)
        if resp.status_code != 200:
            return []
        jobs_data = resp.json()
        if not isinstance(jobs_data, list):
            return []
        results = []

        for j in jobs_data:
            title = j.get("text", "")
            location = j.get("categories", {}).get("location", "")
            team = j.get("categories", {}).get("team", "")
            job_id = j.get("id", "")
            job_url = j.get("hostedUrl", "")
            # Description from lists
            lists = j.get("lists", [])
            desc_parts = [j.get("descriptionPlain", "")]
            for lst in lists:
                desc_parts.append(lst.get("text", "") + ": " + lst.get("content", ""))
            description = "\n".join(desc_parts)

            if not any(kw in title.lower() for kw in title_keywords):
                continue
            loc_lower = location.lower()
            loc_match = any(kw in loc_lower for kw in location_keywords)
            if not loc_match and remote_ok and "remote" not in loc_lower:
                continue

            results.append(RawJob(
                platform="lever",
                external_id=f"{company}_{job_id}",
                title=title,
                company=company.capitalize(),
                location=location,
                description=description,
                url=job_url,
            ))

        return results
