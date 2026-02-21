"""
LinkedIn Easy Apply automation using Playwright.
Handles multi-step Easy Apply forms.
"""
import json
import os
from playwright.async_api import async_playwright, Page
from backend.appliers.base import BaseApplier
from backend.models import Job, UserProfile
from backend.config import get_browser_config

SESSION_FILE = "data/linkedin_session.json"


class LinkedInApplier(BaseApplier):
    platform = "linkedin"

    async def apply(self, job: Job, profile: UserProfile) -> tuple[bool, str]:
        cfg = get_browser_config()
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(
                    headless=cfg.get("headless", True),
                    args=["--no-sandbox"],
                )
                context = await browser.new_context(
                    user_agent=(
                        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/120.0.0.0 Safari/537.36"
                    ),
                    viewport={"width": 1280, "height": 800},
                )
                if os.path.exists(SESSION_FILE):
                    with open(SESSION_FILE) as f:
                        cookies = json.load(f)
                    await context.add_cookies(cookies)

                page = await context.new_page()
                await page.goto(job.url, wait_until="domcontentloaded", timeout=30000)
                await self.random_delay()

                success, msg = await self._do_easy_apply(page, profile)
                await browser.close()
                return success, msg
        except Exception as e:
            return False, str(e)

    async def _do_easy_apply(self, page: Page, profile: UserProfile) -> tuple[bool, str]:
        # Click the Easy Apply button
        easy_apply_btn = await page.query_selector('button.jobs-apply-button, .jobs-s-apply button')
        if not easy_apply_btn:
            return False, "No Easy Apply button found — job may require external application."
        await easy_apply_btn.click()
        await self.random_delay()

        # Handle multi-step modal
        max_steps = 10
        for step in range(max_steps):
            # Fill visible form fields
            await self._fill_form_fields(page, profile)
            await self.random_delay()

            # Check for Submit button
            submit_btn = await page.query_selector('button[aria-label*="Submit application"]')
            if submit_btn:
                await submit_btn.click()
                await self.random_delay()
                return True, "Application submitted via LinkedIn Easy Apply."

            # Click Next / Continue / Review
            next_btn = await page.query_selector(
                'button[aria-label*="Continue"], button[aria-label*="Next"], button[aria-label*="Review"]'
            )
            if next_btn:
                await next_btn.click()
                await self.random_delay()
            else:
                return False, f"Could not find Next or Submit button at step {step + 1}."

        return False, "Exceeded max steps for Easy Apply form."

    async def _fill_form_fields(self, page: Page, profile: UserProfile):
        skills = json.loads(profile.skills or "[]")

        # Text inputs: phone, city, etc.
        inputs = await page.query_selector_all('input[type="text"]:visible, input[type="tel"]:visible')
        for inp in inputs:
            label = await inp.get_attribute("aria-label") or await inp.get_attribute("placeholder") or ""
            label = label.lower()
            val = await inp.input_value()
            if val:
                continue  # Already filled
            if "phone" in label or "mobile" in label:
                await inp.fill(profile.phone or "")
            elif "city" in label or "location" in label:
                await inp.fill(profile.location or "")
            elif "email" in label:
                await inp.fill(profile.email or "")
            elif "name" in label and "first" in label:
                parts = (profile.name or "").split()
                await inp.fill(parts[0] if parts else "")
            elif "name" in label and "last" in label:
                parts = (profile.name or "").split()
                await inp.fill(parts[-1] if len(parts) > 1 else "")
            elif "name" in label:
                await inp.fill(profile.name or "")
            elif "linkedin" in label:
                await inp.fill(profile.linkedin_url or "")
            elif "year" in label or "experience" in label:
                await inp.fill(str(profile.years_experience or ""))

        # Textareas: cover letter / additional info
        textareas = await page.query_selector_all('textarea:visible')
        for ta in textareas:
            val = await ta.input_value()
            if val:
                continue
            label = await ta.get_attribute("aria-label") or ""
            cover = profile.cover_letter_template or ""
            if cover:
                await ta.fill(cover)

        # Select dropdowns: yes/no questions
        selects = await page.query_selector_all('select:visible')
        for sel in selects:
            val = await sel.input_value()
            if not val or val == "":
                # Try to select "Yes" for common yes/no questions
                options = await sel.query_selector_all('option')
                for opt in options:
                    opt_val = await opt.get_attribute("value") or ""
                    opt_text = (await opt.inner_text()).strip().lower()
                    if opt_text in ("yes", "true", "1"):
                        await sel.select_option(value=opt_val)
                        break
