"""
Data models for the Tender Intelligence Pipeline.

All core data structures used across the pipeline stages:
- DocumentElement: individual parsed elements (paragraphs, tables, figures, etc.)
- SectionNode: tree node representing a document section with children
- ProcessedDocument: final output containing the full parsed document
"""

import json
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple


class ElementType(str, Enum):
    """Document element types. Extends str for JSON serialization."""

    HEADING = "heading"
    PARAGRAPH = "paragraph"
    TABLE = "table"
    FIGURE = "figure"
    LIST_ITEM = "list_item"
    CAPTION = "caption"
    FOOTER = "footer"
    HEADER = "header"
    PAGE_NUMBER = "page_number"
    TITLE = "title"
    CODE = "code"
    FORMULA = "formula"
    FOOTNOTE = "footnote"
    UNKNOWN = "unknown"


@dataclass
class TableData:
    """Structured representation of a table."""

    raw_markdown: str
    row_count: int
    col_count: int
    headers: List[str] = field(default_factory=list)
    llm_summary: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "raw_markdown": self.raw_markdown,
            "row_count": self.row_count,
            "col_count": self.col_count,
            "headers": self.headers,
            "llm_summary": self.llm_summary,
        }


@dataclass
class FigureData:
    """Structured representation of a figure/chart."""

    image_path: Optional[str] = None
    caption: Optional[str] = None
    vlm_description: Optional[str] = None
    page: int = 0

    def to_dict(self) -> dict:
        return {
            "image_path": self.image_path,
            "caption": self.caption,
            "vlm_description": self.vlm_description,
            "page": self.page,
        }


@dataclass
class DocumentElement:
    """
    A single parsed document element.
    
    After reconstruction, an element may represent merged content
    spanning multiple pages (is_merged=True, merged_from_pages=[...]).
    """

    id: str
    type: ElementType
    content: str
    page: int = 0
    level: Optional[int] = None  # heading level (1-6) if type=HEADING
    bbox: Optional[Tuple[float, ...]] = None
    confidence: float = 1.0
    metadata: Dict[str, Any] = field(default_factory=dict)
    table_data: Optional[TableData] = None
    figure_data: Optional[FigureData] = None
    is_merged: bool = False
    merged_from_pages: List[int] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = {
            "id": self.id,
            "type": self.type.value,
            "content": self.content,
            "page": self.page,
            "level": self.level,
            "is_merged": self.is_merged,
        }
        if self.table_data:
            d["table_data"] = self.table_data.to_dict()
        if self.figure_data:
            d["figure_data"] = self.figure_data.to_dict()
        if self.merged_from_pages:
            d["merged_from_pages"] = self.merged_from_pages
        return d


@dataclass
class SectionNode:
    """
    A node in the document section tree.

    Leaf sections contain elements (paragraphs, tables, figures).
    Non-leaf sections have children (sub-sections).
    """

    id: str
    heading: str
    level: int
    path: List[str]
    elements: List[DocumentElement] = field(default_factory=list)
    children: List["SectionNode"] = field(default_factory=list)
    page_start: int = 0
    page_end: int = 0

    @property
    def page_range(self) -> Tuple[int, int]:
        return (self.page_start, self.page_end)

    @property
    def full_path(self) -> str:
        return " > ".join(self.path)

    def get_all_tables(self) -> List[TableData]:
        """Recursively collect all tables under this section."""
        tables = []
        for elem in self.elements:
            if elem.table_data:
                tables.append(elem.table_data)
        for child in self.children:
            tables.extend(child.get_all_tables())
        return tables

    def get_all_figures(self) -> List[FigureData]:
        """Recursively collect all figures under this section."""
        figures = []
        for elem in self.elements:
            if elem.figure_data:
                figures.append(elem.figure_data)
        for child in self.children:
            figures.extend(child.get_all_figures())
        return figures

    def count_elements_recursive(self) -> int:
        """Total element count including all descendants."""
        count = len(self.elements)
        for child in self.children:
            count += child.count_elements_recursive()
        return count

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "heading": self.heading,
            "level": self.level,
            "path": self.path,
            "page_range": [self.page_start, self.page_end],
            "elements": [e.to_dict() for e in self.elements],
            "children": [c.to_dict() for c in self.children],
            "stats": {
                "element_count": len(self.elements),
                "table_count": len([e for e in self.elements if e.table_data]),
                "figure_count": len([e for e in self.elements if e.figure_data]),
                "child_section_count": len(self.children),
            },
        }


@dataclass
class ProcessedDocument:
    """Final output of the pipeline — the fully parsed and structured document."""

    filename: str
    total_pages: int
    section_tree: SectionNode
    raw_elements: List[DocumentElement]
    stats: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "filename": self.filename,
            "total_pages": self.total_pages,
            "stats": self.stats,
            "section_tree": self.section_tree.to_dict(),
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)


@dataclass
class Chunk:
    """
    A single chunk of text ready for embedding and vector storage.

    Chunk types:
      - 'micro': individual paragraphs, list items, captions
      - 'table': table markdown + AI summary
      - 'figure': figure caption + VLM description
      - 'section': all content under a section concatenated

    Metadata contains all filtering and parent-child linkage information.
    """

    id: str
    content: str                # the text that gets embedded
    chunk_type: str             # "micro", "table", "figure", "section"
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "content": self.content,
            "chunk_type": self.chunk_type,
            "metadata": self.metadata,
        }
