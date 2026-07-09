"""
Output renderer.

Produces two output files from a ProcessedDocument:
  1. document_tree.json — full structured JSON of the section tree
  2. extraction_report.md — human-readable Markdown report with
     tree visualization, element content, table summaries, and figure descriptions
"""

import json
import logging
from pathlib import Path
from typing import TextIO

from .models import DocumentElement, ElementType, ProcessedDocument, SectionNode

logger = logging.getLogger(__name__)


class OutputRenderer:
    """Render a ProcessedDocument to JSON and Markdown output files."""

    def render_all(self, doc: ProcessedDocument, output_dir: Path) -> dict:
        """
        Write all output files to output_dir.

        Returns a dict mapping output names to file paths.
        """
        output_dir.mkdir(parents=True, exist_ok=True)

        # 1. Full JSON tree
        json_path = output_dir / "document_tree.json"
        json_path.write_text(doc.to_json(indent=2), encoding="utf-8")
        logger.info(f"Written: {json_path}")

        # 2. Markdown report
        md_path = output_dir / "extraction_report.md"
        with open(md_path, "w", encoding="utf-8") as f:
            self._render_markdown(doc, f)
        logger.info(f"Written: {md_path}")

        # 3. Stats
        stats_path = output_dir / "stats.json"
        stats_path.write_text(
            json.dumps(doc.stats, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        logger.info(f"Written: {stats_path}")

        return {
            "json_tree": str(json_path),
            "markdown_report": str(md_path),
            "stats": str(stats_path),
        }

    # ── Markdown Report ──────────────────────────────────────

    def _render_markdown(self, doc: ProcessedDocument, f: TextIO):
        # Header
        f.write("# 📄 Tender Document — Extraction Report\n\n")
        f.write(f"**Source file:** `{doc.filename}`  \n")
        f.write(f"**Total pages:** {doc.total_pages}  \n")
        if "total_time_seconds" in doc.stats:
            f.write(f"**Processing time:** {doc.stats['total_time_seconds']}s  \n")
        f.write("\n")

        # Stats table
        f.write("## 📊 Extraction Statistics\n\n")
        f.write("| Metric | Value |\n")
        f.write("|:---|---:|\n")
        for key, value in doc.stats.items():
            if key == "timings_seconds":
                continue  # skip nested dict
            display_key = key.replace("_", " ").title()
            f.write(f"| {display_key} | {value} |\n")
        f.write("\n")

        # Timings
        timings = doc.stats.get("timings_seconds", {})
        if timings:
            f.write("### ⏱ Stage Timings\n\n")
            f.write("| Stage | Time (s) |\n")
            f.write("|:---|---:|\n")
            for stage, secs in timings.items():
                f.write(f"| {stage.replace('_', ' ').title()} | {secs} |\n")
            f.write("\n")

        # Chunk stats
        chunks_by_type = doc.stats.get("chunks_by_type", {})
        total_chunks = doc.stats.get("total_chunks", 0)
        if total_chunks > 0:
            f.write("### 🧩 Chunk Statistics\n\n")
            f.write(f"**Total chunks:** {total_chunks}\n\n")
            f.write("| Chunk Type | Count |\n")
            f.write("|:---|---:|\n")
            for ctype, count in sorted(chunks_by_type.items()):
                f.write(f"| {ctype.title()} | {count} |\n")
            f.write("\n")

        f.write("---\n\n")

        # Tree view
        f.write("## 🌳 Document Structure\n\n")
        f.write("```\n")
        self._render_tree_ascii(doc.section_tree, f, is_root=True)
        f.write("```\n\n")
        f.write("---\n\n")

        # Detailed sections
        f.write("## 📑 Detailed Content by Section\n\n")
        self._render_section_detail(doc.section_tree, f, depth=0)

    # ── ASCII Tree ───────────────────────────────────────────

    def _render_tree_ascii(
        self,
        node: SectionNode,
        f: TextIO,
        prefix: str = "",
        is_last: bool = True,
        is_root: bool = False,
    ):
        connector = "" if is_root else ("└── " if is_last else "├── ")

        # Badges
        tables = sum(1 for e in node.elements if e.type == ElementType.TABLE)
        figures = sum(1 for e in node.elements if e.type == ElementType.FIGURE)
        paras = sum(1 for e in node.elements if e.type == ElementType.PARAGRAPH)
        lists = sum(1 for e in node.elements if e.type == ElementType.LIST_ITEM)

        badges = []
        if tables:
            badges.append(f"📊{tables}")
        if figures:
            badges.append(f"🖼{figures}")
        if paras:
            badges.append(f"¶{paras}")
        if lists:
            badges.append(f"•{lists}")
        badge_str = f"  [{', '.join(badges)}]" if badges else ""

        # Page range
        page_str = ""
        if node.page_start > 0:
            if node.page_start == node.page_end:
                page_str = f" (p.{node.page_start})"
            else:
                page_str = f" (p.{node.page_start}–{node.page_end})"

        f.write(f"{prefix}{connector}{node.heading}{page_str}{badge_str}\n")

        child_prefix = prefix + (
            "    " if is_root else ("    " if is_last else "│   ")
        )
        for i, child in enumerate(node.children):
            self._render_tree_ascii(
                child, f, child_prefix, i == len(node.children) - 1, False
            )

    # ── Detailed Section Content ─────────────────────────────

    def _render_section_detail(
        self, node: SectionNode, f: TextIO, depth: int
    ):
        if depth > 0:
            heading_md = "#" * min(depth + 1, 6)
            page_str = (
                f"p.{node.page_start}"
                if node.page_start == node.page_end
                else f"p.{node.page_start}–{node.page_end}"
            )
            f.write(f"{heading_md} {node.heading}\n\n")
            f.write(f"📍 *{node.full_path}* | **Pages {page_str}**\n\n")

            for elem in node.elements:
                self._render_element(elem, f)

            if node.elements:
                f.write("---\n\n")

        for child in node.children:
            self._render_section_detail(child, f, depth + 1)

    def _render_element(self, elem: DocumentElement, f: TextIO):
        merge_note = ""
        if elem.is_merged:
            merge_note = f"  \n*⚡ Merged from pages {elem.merged_from_pages}*\n"

        if elem.type == ElementType.PARAGRAPH:
            f.write(f"{elem.content}\n{merge_note}\n")

        elif elem.type == ElementType.TABLE and elem.table_data:
            td = elem.table_data
            f.write(f"**📊 Table** — {td.row_count} rows × {td.col_count} cols (page {elem.page})")
            if elem.is_merged:
                f.write(f" — *merged from pages {elem.merged_from_pages}*")
            f.write("\n\n")

            if td.llm_summary:
                f.write(f"> **🤖 AI Summary:** {td.llm_summary}\n\n")

            f.write(f"{td.raw_markdown}\n\n")

        elif elem.type == ElementType.FIGURE and elem.figure_data:
            fd = elem.figure_data
            f.write(f"**🖼 Figure** (page {elem.page})\n\n")
            if fd.caption:
                f.write(f"*Caption: {fd.caption}*\n\n")
            if fd.vlm_description:
                f.write(f"> **🤖 AI Description:** {fd.vlm_description}\n\n")
            if fd.image_path:
                f.write(f"📎 Image: `{fd.image_path}`\n\n")

        elif elem.type == ElementType.LIST_ITEM:
            # Render each line as a bullet
            for line in elem.content.split("\n"):
                line = line.strip()
                if line:
                    f.write(f"- {line}\n")
            if merge_note:
                f.write(merge_note)
            f.write("\n")

        elif elem.type in (ElementType.CAPTION, ElementType.FOOTNOTE):
            f.write(f"*{elem.content}*\n\n")

        elif elem.type == ElementType.FORMULA:
            f.write(f"$$\n{elem.content}\n$$\n\n")

        elif elem.type == ElementType.CODE:
            f.write(f"```\n{elem.content}\n```\n\n")

        else:
            # Generic fallback
            if elem.content.strip():
                f.write(f"{elem.content}\n{merge_note}\n")
