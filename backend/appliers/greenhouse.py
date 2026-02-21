"""
Greenhouse application form filler using Playwright.
Greenhouse has a consistent form structure across all companies.
"""
import os
from playwright.async_api import async_playwright, Page
from backend.appliers.base import BaseApplier
from backend.models import Job, UserProfile
from backend.config import get_browser_config


class GreenhouseApplier(BaseApplier):
    platform = "greenhouse"

    async def apply(self, job: Job, profile: UserProfile) -> tuple[bool, str]:
        cfg = get_browser_config()
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=cfg.get("headless", True))
                context = await browser.new_context(
                    user_agent=(
                        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                    ),
                    viewport={"width": 1280, "height": 800},
                )
                page = await context.new_page()
                await page.goto(job.url, wait_until="domcontentloaded", timeout=30000)
                await self.random_delay()

                success, msg = await self._fill_greenhouse_form(page, profile)
                await browser.close()
                return success, msg
        except Exception as e:
            return False, str(e)

    async def _fill_greenhouse_form(self, page: Page, profile: UserProfile) -> tuple[bool, str]:
        # Greenhouse standard fields
        await self._fill_input_by_id(page, "first_name", (profile.name or "").split()[0] if profile.name else "")
        parts = (profile.name or "").split()
        await self._fill_input_by_id(page, "last_name", parts[-1] if len(parts) > 1 else "")
        await self._fill_input_by_id(page, "email", profile.email or "")
        await self._fill_input_by_id(page, "phone", profile.phone or "")

        # Resume upload
        if profile.resume_path and os.path.exists(profile.resume_path):
            resume_input = await page.query_selector('input[type="file"]')
            if resume_input:
                await resume_input.set_input_files(profile.resume_path)
                await self.random_delay()

        # Cover letter textarea
        cover_letter_area = await page.query_selector('#cover_letter, textarea[name*="cover"]')
        if cover_letter_area and profile.cover_letter_template:
            await cover_letter_area.fill(profile.cover_letter_template)

        # LinkedIn URL
        linkedin_input = await page.query_selector('input[name*="linkedin"], input[id*="linkedin"]')
        if linkedin_input and profile.linkedin_url:
            await linkedin_input.fill(profile.linkedin_url)

        await self.random_delay()

        # Submit
        submit_btn = await page.query_selector('input[type="submit"]#submit_app, button[type="submit"]')
        if submit_btn:
            await submit_btn.click()
            await self.random_delay()
            return True, "Application submitted via Greenhouse."
        return False, "Could not find Greenhouse submit button."

    async def _fill_input_by_id(self, page: Page, field_id: str, value: str):
        if not value:
            return
        el = await page.query_selector(f'#{field_id}, input[name="{field_id}"]')
        if el:
            val = await el.input_value()
            if not val:
                await el.fill(value)
