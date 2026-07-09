"""
Semantic chunker for the Tender Intelligence Pipeline.

Converts a structured section tree into retrieval-ready chunks at
multiple granularities:
  - micro:   individual paragraphs, list items, captions
  - table:   table markdown + AI summary (if available)
  - figure:  figure caption + VLM description (if available)
  - section: all content under a section concatenated

All chunks carry rich metadata for filtering and parent-child linking.
"""

import logging
import re
import uuid
from typing import Any, Dict, List, Optional

from .models import Chunk, DocumentElement, ElementType, SectionNode

logger = logging.getLogger(__name__)

# Rough token estimate: 1 token ≈ 4 chars (for English text)
_CHARS_PER_TOKEN = 4

# Sentence-boundary regex — handles common abbreviations gracefully
_SENTENCE_SPLIT = re.compile(
    r"(?<=[.!?])\s+(?=[A-Z\d\(\[\"])"
)


class SemanticChunker:
    """
    Convert a SectionNode tree into a flat list of Chunks for vector indexing.

    Parameters:
        max_micro_tokens:   Maximum tokens for a micro-chunk before splitting
                            at sentence boundaries.
        max_section_tokens: Maximum tokens for a section-chunk before truncation.
        min_chunk_chars:    Minimum character length to keep a chunk (skip noise).
    """

    def __init__(
        self,
        max_micro_tokens: int = 500,
        max_section_tokens: int = 1500,
        min_chunk_chars: int = 20,
    ):
        self.max_micro_chars = max_micro_tokens * _CHARS_PER_TOKEN
        self.max_section_chars = max_section_tokens * _CHARS_PER_TOKEN
        self.min_chunk_chars = min_chunk_chars

    def chunk_document(
        self, section_tree: SectionNode, source_file: str = ""
    ) -> List[Chunk]:
        """
        Walk the section tree and produce all chunks.

        Args:
            section_tree: Root SectionNode from HierarchyBuilder.
            source_file:  Original PDF filename (stored in metadata).

        Returns:
            List of Chunk objects ready for embedding.
        """
        chunks: List[Chunk] = []
        self._chunk_section(section_tree, parent_id=None,
                            source_file=source_file, chunks=chunks)

        # Log summary
        type_counts: Dict[str, int] = {}
        for c in chunks:
            type_counts[c.chunk_type] = type_counts.get(c.chunk_type, 0) + 1
        logger.info(
            f"Chunking complete: {len(chunks)} chunks "
            f"({', '.join(f'{v} {k}' for k, v in sorted(type_counts.items()))})"
        )
        return chunks

    # ── Recursive Section Walker ─────────────────────────────

    def _chunk_section(
        self,
        node: SectionNode,
        parent_id: Optional[str],
        source_file: str,
        chunks: List[Chunk],
    ):
        """Process one section node: create its chunks and recurse into children."""
        section_meta = {
            "section_id": node.id,
            "section_heading": node.heading,
            "section_path": node.full_path,
            "parent_section_id": parent_id or "",
            "page_start": node.page_start,
            "page_end": node.page_end,
            "source_file": source_file,
        }

        # ── Micro / Table / Figure chunks for each element ───
        section_text_parts: List[str] = []

        for elem in node.elements:
            if elem.type == ElementType.TABLE and elem.table_data:
                chunk = self._create_table_chunk(elem, section_meta)
                if chunk:
                    chunks.append(chunk)
                    section_text_parts.append(chunk.content)

            elif elem.type == ElementType.FIGURE and elem.figure_data:
                chunk = self._create_figure_chunk(elem, section_meta)
                if chunk:
                    chunks.append(chunk)
                    section_text_parts.append(chunk.content)

            elif elem.type in (
                ElementType.PARAGRAPH,
                ElementType.LIST_ITEM,
                ElementType.CAPTION,
                ElementType.FOOTNOTE,
                ElementType.CODE,
                ElementType.FORMULA,
            ):
                micro_chunks = self._create_micro_chunks(elem, section_meta)
                for mc in micro_chunks:
                    chunks.append(mc)
                    section_text_parts.append(mc.content)

        # ── Section-level chunk ──────────────────────────────
        # Only create if section has content and is not the root
        if section_text_parts and node.id != "root":
            section_chunk = self._create_section_chunk(
                node, section_text_parts, parent_id, source_file
            )
            if section_chunk:
                chunks.append(section_chunk)

        # ── Recurse into child sections ──────────────────────
        for child in node.children:
            self._chunk_section(
                child,
                parent_id=node.id,
                source_file=source_file,
                chunks=chunks,
            )

    # ── Micro Chunks ─────────────────────────────────────────

    def _create_micro_chunks(
        self,
        elem: DocumentElement,
        section_meta: Dict[str, Any],
    ) -> List[Chunk]:
        """
        Create micro-chunks from a text element.

        If the text is short enough, return a single chunk.
        If it's too long, split at sentence boundaries.
        """
        text = elem.content.strip()
        if len(text) < self.min_chunk_chars:
            return []

        meta = {
            **section_meta,
            "chunk_type": "micro",
            "element_type": elem.type.value,
            "element_id": elem.id,
            "page": elem.page,
            "has_ai_summary": False,
        }

        # Short enough — single chunk
        if len(text) <= self.max_micro_chars:
            return [
                Chunk(
                    id=f"micro_{uuid.uuid4().hex[:8]}",
                    content=text,
                    chunk_type="micro",
                    metadata=dict(meta),
                )
            ]

        # Too long — split at sentence boundaries
        sentences = _SENTENCE_SPLIT.split(text)
        chunks: List[Chunk] = []
        current_buf: List[str] = []
        current_len = 0

        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue

            if current_len + len(sentence) > self.max_micro_chars and current_buf:
                chunk_text = " ".join(current_buf)
                if len(chunk_text) >= self.min_chunk_chars:
                    chunks.append(
                        Chunk(
                            id=f"micro_{uuid.uuid4().hex[:8]}",
                            content=chunk_text,
                            chunk_type="micro",
                            metadata=dict(meta),
                        )
                    )
                current_buf = [sentence]
                current_len = len(sentence)
            else:
                current_buf.append(sentence)
                current_len += len(sentence) + 1  # +1 for space

        # Flush remaining
        if current_buf:
            chunk_text = " ".join(current_buf)
            if len(chunk_text) >= self.min_chunk_chars:
                chunks.append(
                    Chunk(
                        id=f"micro_{uuid.uuid4().hex[:8]}",
                        content=chunk_text,
                        chunk_type="micro",
                        metadata=dict(meta),
                    )
                )

        return chunks

    # ── Table Chunks ─────────────────────────────────────────

    def _create_table_chunk(
        self,
        elem: DocumentElement,
        section_meta: Dict[str, Any],
    ) -> Optional[Chunk]:
        """Create a single chunk for a table element."""
        td = elem.table_data
        if not td:
            return None

        # Build content: AI summary first (best for semantic search),
        # then the raw markdown for completeness
        parts: List[str] = []

        if td.llm_summary:
            parts.append(f"Table Summary: {td.llm_summary}")

        header_str = ", ".join(td.headers[:10]) if td.headers else ""
        if header_str:
            parts.append(f"Columns: {header_str}")

        parts.append(f"Table ({td.row_count} rows × {td.col_count} cols):")
        parts.append(td.raw_markdown)

        content = "\n\n".join(parts).strip()
        if len(content) < self.min_chunk_chars:
            return None

        meta = {
            **section_meta,
            "chunk_type": "table",
            "element_type": "table",
            "element_id": elem.id,
            "page": elem.page,
            "has_ai_summary": td.llm_summary is not None,
            "table_rows": td.row_count,
            "table_cols": td.col_count,
        }

        return Chunk(
            id=f"table_{uuid.uuid4().hex[:8]}",
            content=content,
            chunk_type="table",
            metadata=meta,
        )

    # ── Figure Chunks ────────────────────────────────────────

    def _create_figure_chunk(
        self,
        elem: DocumentElement,
        section_meta: Dict[str, Any],
    ) -> Optional[Chunk]:
        """Create a single chunk for a figure element."""
        fd = elem.figure_data
        if not fd:
            return None

        parts: List[str] = []

        if fd.vlm_description:
            parts.append(f"Figure Description: {fd.vlm_description}")
        if fd.caption:
            parts.append(f"Caption: {fd.caption}")

        # Fallback — at minimum we need *something* to embed
        if not parts:
            parts.append(f"Figure on page {elem.page}")

        content = "\n\n".join(parts).strip()
        if len(content) < self.min_chunk_chars:
            return None

        meta = {
            **section_meta,
            "chunk_type": "figure",
            "element_type": "figure",
            "element_id": elem.id,
            "page": elem.page,
            "has_ai_summary": fd.vlm_description is not None,
            "image_path": fd.image_path or "",
        }

        return Chunk(
            id=f"figure_{uuid.uuid4().hex[:8]}",
            content=content,
            chunk_type="figure",
            metadata=meta,
        )

    # ── Section Chunks ───────────────────────────────────────

    def _create_section_chunk(
        self,
        node: SectionNode,
        text_parts: List[str],
        parent_id: Optional[str],
        source_file: str,
    ) -> Optional[Chunk]:
        """
        Create a section-level chunk by concatenating all content in the section.

        This is the 'parent' chunk that micro-chunks link back to.
        """
        full_text = f"Section: {node.heading}\n\n" + "\n\n".join(text_parts)

        # Truncate if too long
        if len(full_text) > self.max_section_chars:
            full_text = (
                full_text[: self.max_section_chars]
                + "\n\n[... section truncated for embedding ...]"
            )

        if len(full_text) < self.min_chunk_chars:
            return None

        meta = {
            "chunk_type": "section",
            "section_id": node.id,
            "section_heading": node.heading,
            "section_path": node.full_path,
            "parent_section_id": parent_id or "",
            "page_start": node.page_start,
            "page_end": node.page_end,
            "source_file": source_file,
            "element_count": len(node.elements),
            "has_ai_summary": False,
        }

        return Chunk(
            id=f"section_{node.id}",
            content=full_text,
            chunk_type="section",
            metadata=meta,
        )
