"""
Lever application form filler using Playwright.
Lever has a consistent form structure across all companies.
"""
import os
from playwright.async_api import async_playwright, Page
from backend.appliers.base import BaseApplier
from backend.models import Job, UserProfile
from backend.config import get_browser_config


class LeverApplier(BaseApplier):
    platform = "lever"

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

                success, msg = await self._fill_lever_form(page, profile)
                await browser.close()
                return success, msg
        except Exception as e:
            return False, str(e)

    async def _fill_lever_form(self, page: Page, profile: UserProfile) -> tuple[bool, str]:
        # Lever standard fields
        await self._fill_by_name(page, "name", profile.name or "")
        await self._fill_by_name(page, "email", profile.email or "")
        await self._fill_by_name(page, "phone", profile.phone or "")
        await self._fill_by_name(page, "org", "")  # Current company (leave blank or fill)
        await self._fill_by_name(page, "urls[LinkedIn]", profile.linkedin_url or "")

        # Resume upload
        if profile.resume_path and os.path.exists(profile.resume_path):
            resume_input = await page.query_selector('input[type="file"]')
            if resume_input:
                await resume_input.set_input_files(profile.resume_path)
                await self.random_delay()

        # Cover letter / additional comments
        comment_area = await page.query_selector('textarea[name="comments"], textarea[data-qa="additional-cards-comment"]')
        if comment_area and profile.cover_letter_template:
            await comment_area.fill(profile.cover_letter_template)

        await self.random_delay()

        # Submit
        submit_btn = await page.query_selector('button[data-qa="btn-submit-application"], input[type="submit"]')
        if submit_btn:
            await submit_btn.click()
            await self.random_delay()
            return True, "Application submitted via Lever."
        return False, "Could not find Lever submit button."

    async def _fill_by_name(self, page: Page, name: str, value: str):
        if not value:
            return
        el = await page.query_selector(f'input[name="{name}"], textarea[name="{name}"]')
        if el:
            val = await el.input_value()
            if not val:
                await el.fill(value)
