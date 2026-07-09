"""
Section hierarchy builder.

Converts a flat list of DocumentElements into a tree of SectionNodes
based on heading levels. Non-heading elements are attached to their
nearest preceding section.
"""

import logging
import uuid
from typing import List

from .models import DocumentElement, ElementType, SectionNode

logger = logging.getLogger(__name__)


class HierarchyBuilder:
    """Build a section tree from a flat element list using heading levels."""

    def build(self, elements: List[DocumentElement]) -> SectionNode:
        """
        Build a section hierarchy tree.

        Algorithm:
            1. Maintain a stack of open sections (stack[0] = root).
            2. When a heading is encountered, pop the stack until we find
               a parent with a strictly lower level, then create a new
               section as a child of that parent.
            3. Non-heading elements are appended to the current (top-of-stack)
               section's element list.

        Returns the root SectionNode.
        """
        root = SectionNode(
            id="root",
            heading="Document Root",
            level=0,
            path=["Document"],
            page_start=elements[0].page if elements else 0,
            page_end=elements[-1].page if elements else 0,
        )

        if not elements:
            return root

        stack: List[SectionNode] = [root]

        for elem in elements:
            if elem.type == ElementType.HEADING:
                level = elem.level if elem.level is not None else 1
                level = max(1, level)

                # Pop stack until parent has a strictly lower level
                while len(stack) > 1 and stack[-1].level >= level:
                    stack.pop()

                parent = stack[-1]
                new_section = SectionNode(
                    id=uuid.uuid4().hex[:8],
                    heading=elem.content.strip(),
                    level=level,
                    path=parent.path + [elem.content.strip()],
                    page_start=elem.page,
                    page_end=elem.page,
                )
                parent.children.append(new_section)
                stack.append(new_section)

            else:
                # Attach to current section
                current = stack[-1]
                current.elements.append(elem)

                # Expand page range
                if elem.page > 0:
                    if current.page_end < elem.page:
                        current.page_end = elem.page
                    if current.page_start == 0 or elem.page < current.page_start:
                        current.page_start = elem.page

        # Finalize page ranges bottom-up
        self._propagate_page_ranges(root)

        total = self._count_sections(root)
        max_depth = self._max_depth(root)
        logger.info(f"Built hierarchy: {total} sections, max depth {max_depth}")

        return root

    def _propagate_page_ranges(self, node: SectionNode):
        """Recursively propagate page ranges from children to parents."""
        for child in node.children:
            self._propagate_page_ranges(child)

        # Collect all page numbers under this node
        pages = [e.page for e in node.elements if e.page > 0]
        for child in node.children:
            if child.page_start > 0:
                pages.append(child.page_start)
            if child.page_end > 0:
                pages.append(child.page_end)

        if pages:
            node.page_start = (
                min(pages)
                if node.page_start == 0
                else min(node.page_start, min(pages))
            )
            node.page_end = max(node.page_end, max(pages))

    def _count_sections(self, node: SectionNode) -> int:
        count = len(node.children)
        for child in node.children:
            count += self._count_sections(child)
        return count

    def _max_depth(self, node: SectionNode, current: int = 0) -> int:
        if not node.children:
            return current
        return max(
            self._max_depth(child, current + 1) for child in node.children
        )
