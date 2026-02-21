from abc import ABC, abstractmethod
from backend.models import Job, UserProfile
from backend.config import get_browser_config
import asyncio
import random


class BaseApplier(ABC):
    platform: str = ""

    def __init__(self):
        self.browser_cfg = get_browser_config()

    async def random_delay(self):
        lo = self.browser_cfg.get("delay_min", 2)
        hi = self.browser_cfg.get("delay_max", 6)
        await asyncio.sleep(random.uniform(lo, hi))

    @abstractmethod
    async def apply(self, job: Job, profile: UserProfile) -> tuple[bool, str]:
        """
        Apply to the job.
        Returns (success: bool, message: str)
        """
        ...
