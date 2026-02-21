"""
LinkedIn scraper using Playwright.
Uses saved session cookies to avoid repeated logins.
Only searches Easy Apply jobs to support auto-apply later.
"""
import json
import os
from playwright.async_api import async_playwright, Page
from backend.scrapers.base import BaseScraper, RawJob
from backend.config import get_browser_config

SESSION_FILE = "data/linkedin_session.json"


class LinkedInScraper(BaseScraper):
    platform = "linkedin"

    async def search(self, job_titles: list[str], locations: list[str]) -> list[RawJob]:
        results: list[RawJob] = []
        cfg = get_browser_config()

        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=cfg.get("headless", True),
                args=["--no-sandbox"],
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

                # Restore saved cookies/session
                if os.path.exists(SESSION_FILE):
                    with open(SESSION_FILE) as f:
                        cookies = json.load(f)
                    await context.add_cookies(cookies)

                page = await context.new_page()

                # Check if logged in
                logged_in = await self._ensure_logged_in(page)
                if not logged_in:
                    print("[LinkedIn] Not logged in. Please log in manually and save session.")
                    return []

                # Save updated session and lock down file permissions
                cookies = await context.cookies()
                os.makedirs("data", exist_ok=True)
                with open(SESSION_FILE, "w") as f:
                    json.dump(cookies, f)
                os.chmod(SESSION_FILE, 0o600)

                for title in job_titles:
                    for location in locations:
                        try:
                            jobs = await self._search_one(page, title, location)
                            results.extend(jobs)
                            await self.random_delay()
                        except Exception as e:
                            print(f"[LinkedIn] Error searching '{title}' in '{location}': {e}")
            finally:
                await browser.close()

        seen = set()
        unique = []
        for j in results:
            if j.external_id not in seen:
                seen.add(j.external_id)
                unique.append(j)
        return unique

    async def _ensure_logged_in(self, page: Page) -> bool:
        await page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=20000)
        await self.random_delay()
        # If redirected to login page, not logged in
        return "feed" in page.url or "mynetwork" in page.url

    async def _search_one(self, page: Page, title: str, location: str) -> list[RawJob]:
        import urllib.parse
        # f_AL=true filters for Easy Apply only
        params = urllib.parse.urlencode({
            "keywords": title,
            "location": location,
            "f_AL": "true",
            "sortBy": "DD",
        })
        url = f"https://www.linkedin.com/jobs/search/?{params}"
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await self.random_delay()

        jobs = []
        # Scroll to load more results
        for _ in range(2):
            await page.evaluate("window.scrollBy(0, 800)")
            await self.random_delay()

        cards = await page.query_selector_all('.job-card-container, .jobs-search-results__list-item')
        for card in cards[:12]:
            try:
                job = await self._parse_card(page, card)
                if job:
                    jobs.append(job)
            except Exception as e:
                print(f"[LinkedIn] Card parse error: {e}")

        return jobs

    async def _parse_card(self, page: Page, card) -> RawJob | None:
        link_el = await card.query_selector('a.job-card-list__title, a.job-card-container__link')
        if not link_el:
            return None
        href = await link_el.get_attribute("href") or ""
        # Extract job ID from URL like /jobs/view/1234567890/
        import re
        match = re.search(r'/jobs/view/(\d+)', href)
        if not match:
            return None
        job_id = match.group(1)

        title = (await link_el.inner_text()).strip()

        company_el = await card.query_selector('.job-card-container__company-name, .artdeco-entity-lockup__subtitle')
        company = (await company_el.inner_text()).strip() if company_el else ""

        location_el = await card.query_selector('.job-card-container__metadata-item, .job-card-container__metadata-wrapper li')
        location = (await location_el.inner_text()).strip() if location_el else ""

        job_url = f"https://www.linkedin.com/jobs/view/{job_id}/"
        description = await self._get_description(page, job_url)

        return RawJob(
            platform="linkedin",
            external_id=job_id,
            title=title,
            company=company,
            location=location,
            description=description,
            url=job_url,
        )

    async def _get_description(self, page: Page, url: str) -> str:
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=20000)
            await self.random_delay()
            # Click "Show more" if present
            show_more = await page.query_selector('button.show-more-less-html__button')
            if show_more:
                await show_more.click()
                await self.random_delay()
            desc_el = await page.query_selector('.jobs-description__content, .show-more-less-html__markup')
            if desc_el:
                return (await desc_el.inner_text()).strip()
        except Exception as e:
            print(f"[LinkedIn] Description fetch error: {e}")
        return ""
