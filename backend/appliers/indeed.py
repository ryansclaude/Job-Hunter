"""
Indeed Apply automation using Playwright.
Indeed's apply flow varies — some jobs use Indeed Apply, others redirect externally.
"""
import json
from playwright.async_api import async_playwright, Page
from backend.appliers.base import BaseApplier
from backend.models import Job, UserProfile
from backend.config import get_browser_config


class IndeedApplier(BaseApplier):
    platform = "indeed"

    async def apply(self, job: Job, profile: UserProfile) -> tuple[bool, str]:
        cfg = get_browser_config()
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(
                    headless=cfg.get("headless", True),
                    args=["--no-sandbox", "--disable-blink-features=AutomationControlled"],
                )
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

                success, msg = await self._do_apply(page, profile)
                await browser.close()
                return success, msg
        except Exception as e:
            return False, str(e)

    async def _do_apply(self, page: Page, profile: UserProfile) -> tuple[bool, str]:
        # Check if there's an Indeed Apply button
        apply_btn = await page.query_selector('button[id*="indeedApplyButton"], .ia-continueButton, button[aria-label*="Apply now"]')
        if not apply_btn:
            return False, "No Indeed Apply button found — external application required."

        await apply_btn.click()
        await self.random_delay()

        max_steps = 8
        for step in range(max_steps):
            await self._fill_form_fields(page, profile)
            await self.random_delay()

            # Submit button
            submit_btn = await page.query_selector('button[aria-label*="Submit"], .ia-continueButton[data-testid*="submit"]')
            if submit_btn:
                await submit_btn.click()
                await self.random_delay()
                return True, "Application submitted via Indeed Apply."

            # Continue button
            continue_btn = await page.query_selector('.ia-continueButton, button[data-testid="continue-button"]')
            if continue_btn:
                await continue_btn.click()
                await self.random_delay()
            else:
                return False, f"Stuck at step {step + 1} — could not find Continue or Submit."

        return False, "Exceeded max steps for Indeed Apply."

    async def _fill_form_fields(self, page: Page, profile: UserProfile):
        inputs = await page.query_selector_all('input[type="text"]:visible, input[type="tel"]:visible, input[type="email"]:visible')
        for inp in inputs:
            val = await inp.input_value()
            if val:
                continue
            label = (await inp.get_attribute("aria-label") or await inp.get_attribute("placeholder") or "").lower()
            if "phone" in label:
                await inp.fill(profile.phone or "")
            elif "email" in label:
                await inp.fill(profile.email or "")
            elif "first" in label and "name" in label:
                parts = (profile.name or "").split()
                await inp.fill(parts[0] if parts else "")
            elif "last" in label and "name" in label:
                parts = (profile.name or "").split()
                await inp.fill(parts[-1] if len(parts) > 1 else "")
            elif "name" in label:
                await inp.fill(profile.name or "")
            elif "city" in label or "location" in label:
                await inp.fill(profile.location or "")

        textareas = await page.query_selector_all('textarea:visible')
        for ta in textareas:
            val = await ta.input_value()
            if not val and profile.cover_letter_template:
                await ta.fill(profile.cover_letter_template)
