"""
Visual understanding layer using Cloud APIs (OpenAI-compatible).

Generates:
  - LLM summaries for complex tables (text model)
  - VLM descriptions for figures/charts (vision model)

Simple tables get template-based summaries to save LLM calls.
"""

import base64
import logging
from pathlib import Path
from typing import Optional

from openai import OpenAI

from .models import DocumentElement, ElementType, SectionNode

logger = logging.getLogger(__name__)


class CloudUnderstanding:
    """Use Cloud APIs (OpenAI format) to generate semantic summaries of tables and figures."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        text_model: str = "gpt-4o-mini",
        vision_model: str = "gpt-4o-mini",
        max_workers: int = 1,
    ):
        """
        Initialize the cloud client.
        
        Args:
            api_key: OpenAI-compatible API key. If None, falls back to env vars.
            base_url: Optional custom base URL (e.g. for Groq, OpenRouter).
            text_model: Model name for text (tables).
            vision_model: Model name for vision (figures).
            max_workers: Number of parallel calls to make.
        """
        self.text_model = text_model
        self.vision_model = vision_model
        self.max_workers = max_workers
        
        # The openai client automatically picks up OPENAI_API_KEY and OPENAI_BASE_URL 
        # from the environment if api_key/base_url are not explicitly provided.
        try:
            self.client = OpenAI(api_key=api_key, base_url=base_url)
        except Exception as e:
            self.client = None
            logger.debug(f"Cloud API client not initialized: {e}")

    # ── Connectivity ─────────────────────────────────────────

    def is_available(self) -> bool:
        """Check if the API key or base_url is present."""
        return self.client is not None and bool(self.client.api_key or self.client.base_url)

    def get_available_models(self) -> list:
        """Return the active models being used (dummy list for compatibility)."""
        return [self.text_model, self.vision_model]

    # ── Core Generation ──────────────────────────────────────

    def _generate(self, prompt: str, model: Optional[str] = None) -> Optional[str]:
        """Generate text from a prompt."""
        model = model or self.text_model
        try:
            response = self.client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=500,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"LLM request failed: {e}")
            return None

    def _generate_with_image(
        self, prompt: str, image_path: str
    ) -> Optional[str]:
        """Generate text from a prompt + image using a vision model."""
        try:
            # Detect mime type based on extension
            ext = Path(image_path).suffix.lower()
            mime_type = "image/png" if ext == ".png" else "image/jpeg"
            
            img_bytes = Path(image_path).read_bytes()
            image_b64 = base64.b64encode(img_bytes).decode("utf-8")

            response = self.client.chat.completions.create(
                model=self.vision_model,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:{mime_type};base64,{image_b64}",
                                    "detail": "high"
                                },
                            },
                        ],
                    }
                ],
                temperature=0.3,
                max_tokens=500,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"Vision request failed: {e}")
            return None

    # ── Table Summarization ──────────────────────────────────

    def summarize_table(
        self,
        table_markdown: str,
        section_path: str = "",
        page: int = 0,
    ) -> Optional[str]:
        """Generate a semantic summary of a table."""
        prompt = (
            "Analyze this table from a tender/RFP document.\n\n"
            f"Section: {section_path}\n"
            f"Page: {page}\n\n"
            f"Table:\n{table_markdown}\n\n"
            "Write a concise 2-3 sentence summary: what does this table contain, "
            "what is its purpose, and what are the key requirements or data points?\n\n"
            "Summary:"
        )
        return self._generate(prompt)

    # ── Image Description ────────────────────────────────────

    def describe_image(
        self,
        image_path: str,
        section_path: str = "",
        caption: str = "",
    ) -> Optional[str]:
        """Generate a semantic description of a figure/chart."""
        prompt = (
            "Describe this figure/chart from a tender/RFP document.\n\n"
            f"Section: {section_path}\n"
            f"Caption: {caption if caption else 'No caption provided'}\n\n"
            "What does this figure show? Describe the key information, "
            "data points, or visual elements. Be specific and concise (2-4 sentences).\n\n"
            "Description:"
        )
        return self._generate_with_image(prompt, image_path)

    # ── Complexity Check ─────────────────────────────────────

    @staticmethod
    def needs_llm_summary(
        table_markdown: str, row_count: int, col_count: int
    ) -> bool:
        """
        Decide if a table is complex enough to warrant an LLM summary.

        Simple key-value or contact tables get a template summary instead.
        """
        # Very small tables → template
        if row_count <= 2 and col_count <= 2:
            return False
        if row_count <= 1:
            return False

        # Contact/address tables → template
        simple_headers = {
            "name", "address", "phone", "email", "contact",
            "tel", "fax", "designation", "mobile", "pin",
        }
        first_line = table_markdown.strip().split("\n")[0].lower()
        matching = sum(1 for h in simple_headers if h in first_line)
        if matching >= 2 and row_count <= 4:
            return False

        return True

    # ── Tree Processing ──────────────────────────────────────

    def process_section_tree(
        self,
        root: SectionNode,
        skip_table_summary: bool = False,
        skip_image_summary: bool = False,
        progress_callback=None,
    ) -> tuple:
        """
        Walk the section tree and summarize all tables + describe all figures in parallel.

        Returns (table_count, figure_count) of items processed.
        """
        import concurrent.futures

        tasks = []

        def _collect_tasks(node: SectionNode):
            for elem in node.elements:
                # ── Tables ───────────────────────────────
                if elem.type == ElementType.TABLE and elem.table_data and not skip_table_summary:
                    td = elem.table_data
                    if self.needs_llm_summary(td.raw_markdown, td.row_count, td.col_count):
                        tasks.append((elem, "table", node.full_path))
                    else:
                        # Template summary for simple tables
                        hdr_str = ", ".join(td.headers[:5]) if td.headers else "N/A"
                        td.llm_summary = (
                            f"Simple {td.row_count}×{td.col_count} table "
                            f"in section '{node.heading}' "
                            f"with columns: {hdr_str}."
                        )

                # ── Figures ──────────────────────────────
                elif elem.type == ElementType.FIGURE and elem.figure_data and not skip_image_summary:
                    fd = elem.figure_data
                    if fd.image_path and Path(fd.image_path).exists():
                        tasks.append((elem, "figure", node.full_path))

            for child in node.children:
                _collect_tasks(child)

        _collect_tasks(root)

        def _process_task(task):
            elem, task_type, section_path = task
            if task_type == "table":
                td = elem.table_data
                logger.info(f"Summarizing table (p.{elem.page}, {td.row_count}×{td.col_count})...")
                summary = self.summarize_table(
                    td.raw_markdown,
                    section_path=section_path,
                    page=elem.page,
                )
                if summary:
                    td.llm_summary = summary
                    if progress_callback:
                        progress_callback(
                            f"✓ Table summarized (p.{elem.page}, "
                            f"{td.row_count}×{td.col_count})"
                        )
                    return "table"
            elif task_type == "figure":
                fd = elem.figure_data
                logger.info(f"Describing figure (p.{elem.page})...")
                desc = self.describe_image(
                    fd.image_path,
                    section_path=section_path,
                    caption=fd.caption or "",
                )
                if desc:
                    fd.vlm_description = desc
                    if progress_callback:
                        progress_callback(f"✓ Figure described (p.{elem.page})")
                    return "figure"
            return None

        # Execute tasks in parallel
        table_count = 0
        figure_count = 0
        
        if tasks:
            with concurrent.futures.ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                results = list(executor.map(_process_task, tasks))
            table_count = results.count("table")
            figure_count = results.count("figure")

        logger.info(
            f"Understanding complete: {table_count} tables summarized, "
            f"{figure_count} figures described"
        )
        return table_count, figure_count
