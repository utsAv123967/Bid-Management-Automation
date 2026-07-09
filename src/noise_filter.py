"""
Noise filtering for parsed document elements.

Removes repeating headers, footers, page numbers, watermarks,
and other non-content elements that would pollute chunks.
"""

import logging
import re
from typing import List, Optional

from .models import DocumentElement, ElementType

logger = logging.getLogger(__name__)

# Patterns that match common noise in tender PDFs
_NOISE_PATTERNS = [
    r"^Page\s+\d+\s*(of\s+\d+)?$",         # "Page 3 of 50"
    r"^\d+\s*$",                              # standalone page numbers
    r"^[-–—_=\s]{5,}$",                       # separator lines
    r"^(Confidential|CONFIDENTIAL)[\s.]*$",   # watermarks
    r"^(Draft|DRAFT|Version\s+\d+)[\s.]*$",   # version markers
    r"^(Continued|contd\.?|cont'd)[\s.]*$",   # continuation markers
]

# Element types that are always noise
_NOISE_TYPES = frozenset({
    ElementType.FOOTER,
    ElementType.HEADER,
    ElementType.PAGE_NUMBER,
})


class NoiseFilter:
    """Filter noise elements from a parsed document."""

    def __init__(self, custom_patterns: Optional[List[str]] = None):
        all_patterns = _NOISE_PATTERNS + (custom_patterns or [])
        self._compiled = [re.compile(p, re.IGNORECASE) for p in all_patterns]

    def filter(self, elements: List[DocumentElement]) -> List[DocumentElement]:
        """
        Remove noise elements, returning only content-bearing elements.

        Logs how many elements were removed.
        """
        filtered = []
        removed = 0

        for elem in elements:
            if self._is_noise(elem):
                removed += 1
                logger.debug(f"Noise removed (p.{elem.page}): [{elem.type.value}] {elem.content[:60]!r}")
                continue
            filtered.append(elem)

        logger.info(f"Noise filter: removed {removed}/{len(elements)} elements")
        return filtered

    def _is_noise(self, elem: DocumentElement) -> bool:
        # Type-based filtering
        if elem.type in _NOISE_TYPES:
            return True

        text = elem.content.strip()

        # Empty or trivially short content
        if len(text) < 3:
            return True

        # Pattern matching
        for pattern in self._compiled:
            if pattern.match(text):
                return True

        return False
