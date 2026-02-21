"""
Indeed scraper using Playwright.
Searches Indeed job listings and extracts job details.
"""
import re
import hashlib
from playwright.async_api import async_playwright, Page
from backend.scrapers.base import BaseScraper, RawJob
from backend.config import get_browser_config


class IndeedScraper(BaseScraper):
    platform = "indeed"

    async def search(self, job_titles: list[str], locations: list[str]) -> list[RawJob]:
        results: list[RawJob] = []
        cfg = get_browser_config()

        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=cfg.get("headless", True),
                args=["--no-sandbox", "--disable-blink-features=AutomationControlled"],
            )
            try:
                context = await browser.new_context(
                    user_agent=(
                        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/120.0.0.0 Safari/537.36"
                    ),
                    viewport={"width": 1280, "height": 800},
                )
                page = await context.new_page()

                for title in job_titles:
                    for location in locations:
                        try:
                            jobs = await self._search_one(page, title, location)
                            results.extend(jobs)
                            await self.random_delay()
                        except Exception as e:
                            print(f"[Indeed] Error searching '{title}' in '{location}': {e}")
            finally:
                await browser.close()

        # Deduplicate by external_id
        seen = set()
        unique = []
        for j in results:
            if j.external_id not in seen:
                seen.add(j.external_id)
                unique.append(j)
        return unique

    async def _search_one(self, page: Page, title: str, location: str) -> list[RawJob]:
        import urllib.parse
        query = urllib.parse.urlencode({"q": title, "l": location})
        url = f"https://www.indeed.com/jobs?{query}&sort=date"
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await self.random_delay()

        jobs = []
        # Collect job cards
        cards = await page.query_selector_all('[data-jk]')
        for card in cards[:15]:  # limit per search
            try:
                job = await self._parse_card(page, card)
                if job:
                    jobs.append(job)
                    await self.random_delay()
            except Exception as e:
                print(f"[Indeed] Card parse error: {e}")

        return jobs

    async def _parse_card(self, page: Page, card) -> RawJob | None:
        jk = await card.get_attribute("data-jk")
        if not jk:
            return None

        title_el = await card.query_selector('[data-testid="jobTitle"] span, .jobTitle span')
        title = (await title_el.inner_text()).strip() if title_el else ""

        company_el = await card.query_selector('[data-testid="company-name"], .companyName')
        company = (await company_el.inner_text()).strip() if company_el else ""

        location_el = await card.query_selector('[data-testid="text-location"], .companyLocation')
        location = (await location_el.inner_text()).strip() if location_el else ""

        salary_el = await card.query_selector('[data-testid="attribute_snippet_testid"], .salary-snippet-container')
        salary = (await salary_el.inner_text()).strip() if salary_el else ""

        job_url = f"https://www.indeed.com/viewjob?jk={jk}"
        description = await self._get_description(page, jk)

        return RawJob(
            platform="indeed",
            external_id=jk,
            title=title,
            company=company,
            location=location,
            description=description,
            url=job_url,
            salary_text=salary,
        )

    async def _get_description(self, page: Page, jk: str) -> str:
        try:
            detail_url = f"https://www.indeed.com/viewjob?jk={jk}"
            await page.goto(detail_url, wait_until="domcontentloaded", timeout=20000)
            await self.random_delay()
            desc_el = await page.query_selector('#jobDescriptionText, .jobsearch-jobDescriptionText')
            if desc_el:
                return (await desc_el.inner_text()).strip()
        except Exception as e:
            print(f"[Indeed] Description fetch error for {jk}: {e}")
        return ""
