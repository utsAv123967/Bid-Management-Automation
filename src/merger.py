"""
Logical reconstruction engine.

Merges document elements that are logically continuous but split
across page boundaries:
  - Paragraphs cut mid-sentence
  - Tables spanning multiple pages
  - Numbered/bullet lists broken across pages

Execution order matters — paragraphs first (simplest), then lists,
then tables (most complex).
"""

import logging
import re
from typing import List, Optional

from .models import DocumentElement, ElementType, TableData

logger = logging.getLogger(__name__)


class LogicalMerger:
    """Merge cross-page elements that belong together."""

    def merge_all(self, elements: List[DocumentElement]) -> List[DocumentElement]:
        """
        Run all merge passes in the correct order.

        Order:
            1. Paragraphs (simplest, least risky)
            2. Lists
            3. Tables (most complex)
        """
        logger.info("Starting logical reconstruction...")
        elements = self._merge_paragraphs(elements)
        elements = self._merge_lists(elements)
        elements = self._merge_tables(elements)
        return elements

    # ── Paragraph Merging ────────────────────────────────────

    def _merge_paragraphs(self, elements: List[DocumentElement]) -> List[DocumentElement]:
        """Merge paragraphs that continue across page boundaries."""
        if len(elements) < 2:
            return elements

        merged = [elements[0]]
        count = 0

        for curr in elements[1:]:
            prev = merged[-1]

            if self._should_merge_paragraphs(prev, curr):
                prev.content = prev.content.rstrip() + " " + curr.content.lstrip()
                prev.is_merged = True
                self._track_pages(prev, curr)
                count += 1
            else:
                merged.append(curr)

        logger.info(f"  Paragraph merging: {count} merges")
        return merged

    def _should_merge_paragraphs(
        self, para_a: DocumentElement, para_b: DocumentElement
    ) -> bool:
        if para_a.type != ElementType.PARAGRAPH or para_b.type != ElementType.PARAGRAPH:
            return False
        if para_b.page != para_a.page + 1:
            return False

        text_a = para_a.content.strip()
        text_b = para_b.content.strip()
        if not text_a or not text_b:
            return False

        # Sentence is incomplete (no terminal punctuation)
        if text_a[-1] not in ".!?;:\"')":
            return True

        # Next paragraph starts with lowercase (continuation signal)
        if text_b[0].islower():
            return True

        return False

    # ── List Merging ─────────────────────────────────────────

    def _merge_lists(self, elements: List[DocumentElement]) -> List[DocumentElement]:
        """Merge list items that continue across page boundaries."""
        if len(elements) < 2:
            return elements

        merged = [elements[0]]
        count = 0

        for curr in elements[1:]:
            prev = merged[-1]

            if self._should_merge_lists(prev, curr):
                prev.content = prev.content.rstrip() + "\n" + curr.content.lstrip()
                prev.is_merged = True
                self._track_pages(prev, curr)
                count += 1
            else:
                merged.append(curr)

        logger.info(f"  List merging: {count} merges")
        return merged

    def _should_merge_lists(
        self, item_a: DocumentElement, item_b: DocumentElement
    ) -> bool:
        if item_a.type != ElementType.LIST_ITEM or item_b.type != ElementType.LIST_ITEM:
            return False
        if item_b.page != item_a.page + 1:
            return False

        # Check numbering continuity
        lines_a = item_a.content.strip().split("\n")
        lines_b = item_b.content.strip().split("\n")

        num_a = self._extract_list_number(lines_a[-1])
        num_b = self._extract_list_number(lines_b[0])

        if num_a is not None and num_b is not None and num_b == num_a + 1:
            return True

        return False

    def _extract_list_number(self, text: str) -> Optional[int]:
        """Try to extract a sequential number from a list item."""
        text = text.strip()

        # Arabic numerals: "1.", "2)", "3. "
        m = re.match(r"^(\d+)[.)]\s", text)
        if m:
            return int(m.group(1))

        # Roman numerals: "(i)", "(ii)", "(iii)"
        _ROMAN = {
            "i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5,
            "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10,
            "xi": 11, "xii": 12,
        }
        m = re.match(r"^\(([ivxlcdm]+)\)", text.lower())
        if m:
            return _ROMAN.get(m.group(1))

        # Letters: "a)", "b.", "c) "
        m = re.match(r"^([a-z])[.)]\s", text.lower())
        if m:
            return ord(m.group(1)) - ord("a") + 1

        return None

    # ── Table Merging ────────────────────────────────────────

    def _merge_tables(self, elements: List[DocumentElement]) -> List[DocumentElement]:
        """Merge tables that span across page boundaries."""
        if len(elements) < 2:
            return elements

        merged = [elements[0]]
        count = 0

        for curr in elements[1:]:
            prev = merged[-1]

            if self._should_merge_tables(prev, curr):
                merged[-1] = self._do_merge_tables(prev, curr)
                count += 1
            else:
                merged.append(curr)

        logger.info(f"  Table merging: {count} merges")
        return merged

    def _should_merge_tables(
        self, table_a: DocumentElement, table_b: DocumentElement
    ) -> bool:
        if table_a.type != ElementType.TABLE or table_b.type != ElementType.TABLE:
            return False
        if table_b.page != table_a.page + 1:
            return False
        if not table_a.table_data or not table_b.table_data:
            return False

        td_a = table_a.table_data
        td_b = table_b.table_data

        # Column count must match
        if td_a.col_count != td_b.col_count:
            return False

        # If both have headers and headers match → repeated header = continuation
        if td_a.headers and td_b.headers:
            norm_a = [h.lower().strip() for h in td_a.headers]
            norm_b = [h.lower().strip() for h in td_b.headers]
            if norm_a == norm_b:
                return True

        # Table A shouldn't end with a total/summary row
        last_line = td_a.raw_markdown.strip().split("\n")[-1].lower()
        totals = ["total", "sum", "grand total", "sub-total", "subtotal", "aggregate"]
        if any(t in last_line for t in totals):
            return False

        # Same col count on consecutive pages with no total → likely continuation
        return True

    def _do_merge_tables(
        self, table_a: DocumentElement, table_b: DocumentElement
    ) -> DocumentElement:
        """Merge table_b's data rows into table_a."""
        lines_a = table_a.table_data.raw_markdown.strip().split("\n")
        lines_b = table_b.table_data.raw_markdown.strip().split("\n")

        # Detect repeated header in table_b and skip it
        skip_b = 0
        if len(lines_b) >= 2 and len(lines_a) >= 1:
            header_a = lines_a[0].strip().lower()
            header_b = lines_b[0].strip().lower()
            if header_a == header_b:
                # Skip header row + separator row (if present)
                skip_b = 1
                if len(lines_b) > 1 and re.match(r"^[\s|:-]+$", lines_b[1]):
                    skip_b = 2

        merged_md = "\n".join(lines_a + lines_b[skip_b:])

        # Recount rows (exclude separator lines)
        data_lines = [
            l for l in merged_md.split("\n")
            if l.strip() and not re.match(r"^[\s|:-]+$", l)
        ]

        table_a.table_data.raw_markdown = merged_md
        table_a.table_data.row_count = len(data_lines)
        table_a.content = merged_md
        table_a.is_merged = True
        self._track_pages(table_a, table_b)

        return table_a

    # ── Helpers ───────────────────────────────────────────────

    @staticmethod
    def _track_pages(target: DocumentElement, source: DocumentElement):
        """Track which pages an element was merged from."""
        if target.page not in target.merged_from_pages:
            target.merged_from_pages.append(target.page)
        if source.page not in target.merged_from_pages:
            target.merged_from_pages.append(source.page)
