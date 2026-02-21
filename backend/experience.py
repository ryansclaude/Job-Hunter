"""Extract the minimum years of experience required from a job description."""
import re
from typing import Optional

_PATTERNS = [
    r'(\d+)\s*[-–]\s*\d+\s+years?',
    r'(?:at\s+least|minimum(?:\s+of)?|min\.?)\s+(\d+)\s+years?',
    r'(\d+)\+\s*years?\s+(?:of\s+)?(?:experience|exp\.?)',
    r'(\d+)\s+years?\s+(?:of\s+)?(?:experience|exp\.?)',
    r'experience\s+of\s+(\d+)\+?\s+years?',
    r'(\d+)\s+year\s+(?:of\s+)?(?:experience|exp\.?)',
]
_COMPILED = [re.compile(p, re.IGNORECASE) for p in _PATTERNS]


def extract_min_experience(text: str) -> Optional[int]:
    """Return the minimum years of experience extracted from text, or None."""
    if not text:
        return None
    found = []
    for pattern in _COMPILED:
        for m in pattern.finditer(text):
            try:
                found.append(int(m.group(1)))
            except (IndexError, ValueError):
                pass
    return min(found) if found else None
