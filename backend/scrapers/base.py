from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, Callable
import asyncio
import random
from backend.config import get_browser_config


@dataclass
class RawJob:
    platform: str
    external_id: str
    title: str
    company: str
    location: str
    description: str
    url: str
    salary_text: str = ""


class BaseScraper(ABC):
    platform: str = ""

    def __init__(self):
        self.browser_cfg = get_browser_config()

    async def random_delay(self):
        lo = self.browser_cfg.get("delay_min", 2)
        hi = self.browser_cfg.get("delay_max", 6)
        await asyncio.sleep(random.uniform(lo, hi))

    async def with_retry(self, coro_func, max_retries: int = 3, base_delay: float = 2.0):
        """Call an async callable with exponential backoff on failure."""
        for attempt in range(max_retries + 1):
            try:
                return await coro_func()
            except Exception as e:
                if attempt == max_retries:
                    raise
                wait = base_delay * (2 ** attempt)
                print(f"[{self.platform}] Attempt {attempt + 1} failed: {e}. Retrying in {wait:.1f}s...")
                await asyncio.sleep(wait)

    @abstractmethod
    async def search(self, job_titles: list[str], locations: list[str], on_progress: Optional[Callable] = None) -> list[RawJob]:
        """Search for jobs and return a list of RawJob objects."""
        ...
