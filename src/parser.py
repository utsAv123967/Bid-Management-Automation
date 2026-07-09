"""
PDF parsing using Docling.

Converts a PDF file into a flat list of DocumentElements with types,
page numbers, bounding boxes, and extracted table/figure data.
"""

import logging
import os
import uuid
from pathlib import Path
from typing import List, Optional, Tuple

# Fix for RapidOCR "Unsupported configuration: torch.PP-OCRv6.det.small"
os.environ["DOCLING_RAPIDOCR_ENGINE"] = "onnxruntime"

from .models import DocumentElement, ElementType, FigureData, TableData

logger = logging.getLogger(__name__)

# Map Docling label strings to our ElementType
_LABEL_MAP = {
    "title": ElementType.TITLE,
    "section_header": ElementType.HEADING,
    "text": ElementType.PARAGRAPH,
    "paragraph": ElementType.PARAGRAPH,
    "list_item": ElementType.LIST_ITEM,
    "table": ElementType.TABLE,
    "picture": ElementType.FIGURE,
    "caption": ElementType.CAPTION,
    "page_header": ElementType.HEADER,
    "page_footer": ElementType.FOOTER,
    "footnote": ElementType.FOOTNOTE,
    "formula": ElementType.FORMULA,
    "code": ElementType.CODE,
    "reference": ElementType.PARAGRAPH,
    "key_value_region": ElementType.PARAGRAPH,
    "document_index": ElementType.PARAGRAPH,
    "form": ElementType.PARAGRAPH,
    "checkbox_selected": ElementType.PARAGRAPH,
    "checkbox_unselected": ElementType.PARAGRAPH,
}


def _get_page_and_bbox(item) -> Tuple[int, Optional[Tuple[float, ...]]]:
    """Extract page number and bounding box from a Docling item's provenance."""
    page = 0
    bbox = None
    try:
        if hasattr(item, "prov") and item.prov:
            for prov in item.prov:
                page = getattr(prov, "page_no", 0) or 0
                raw_bbox = getattr(prov, "bbox", None)
                if raw_bbox is not None:
                    if hasattr(raw_bbox, "l"):
                        bbox = (raw_bbox.l, raw_bbox.t, raw_bbox.r, raw_bbox.b)
                    elif isinstance(raw_bbox, (list, tuple)) and len(raw_bbox) == 4:
                        bbox = tuple(raw_bbox)
                break  # use first provenance entry
    except Exception as e:
        logger.debug(f"Could not extract provenance: {e}")
    return page, bbox


def _parse_table_markdown(md: str) -> Tuple[int, int, List[str]]:
    """Parse a markdown table string to extract row count, col count, headers."""
    lines = [
        line
        for line in md.strip().split("\n")
        if line.strip() and not all(c in "-| " for c in line.strip())
    ]
    row_count = len(lines)
    col_count = 0
    headers = []
    if lines:
        cells = [c.strip() for c in lines[0].split("|")]
        # strip empty first/last from leading/trailing pipes
        cells = [c for c in cells if c]
        col_count = len(cells)
        headers = cells
    return row_count, col_count, headers


class DoclingParser:
    """Parse PDF using Docling and convert to DocumentElement list."""

    def __init__(self, images_dir: Optional[Path] = None, fast_mode: bool = False):
        self.images_dir = images_dir
        self.fast_mode = fast_mode
        if images_dir:
            images_dir.mkdir(parents=True, exist_ok=True)

    def parse(self, pdf_path: str) -> Tuple[List[DocumentElement], int]:
        """
        Parse a PDF file.

        Returns:
            (elements, total_pages) where elements is an ordered list
            of DocumentElements in reading order.
        """
        from docling.datamodel.base_models import InputFormat
        from docling.datamodel.pipeline_options import PdfPipelineOptions
        from docling.datamodel.accelerator_options import AcceleratorOptions
        from docling.document_converter import DocumentConverter, PdfFormatOption
        from docling.backend.pypdfium2_backend import PyPdfiumDocumentBackend

        logger.info(f"Parsing PDF: {pdf_path}")

        # Configure pipeline — use pypdfium2 backend to avoid std::bad_alloc
        # The default docling-parse C++ backend crashes on large/complex PDFs.
        pipeline_options = PdfPipelineOptions()
        pipeline_options.generate_picture_images = True
        pipeline_options.images_scale = 1.0
        pipeline_options.accelerator_options = AcceleratorOptions(
            num_threads=4, device="cpu"
        )

        if self.fast_mode:
            # Fast mode: skip OCR (use embedded text), use fast table detection
            pipeline_options.do_ocr = False
            pipeline_options.force_backend_text = True
            try:
                from docling.datamodel.pipeline_options import TableFormerMode
                pipeline_options.table_structure_options.mode = TableFormerMode.FAST
            except ImportError:
                pass  # TableFormerMode may not be available in all versions

        converter = DocumentConverter(
            format_options={
                InputFormat.PDF: PdfFormatOption(
                    pipeline_options=pipeline_options,
                    backend=PyPdfiumDocumentBackend,
                )
            }
        )

        result = converter.convert(pdf_path)
        doc = result.document

        # Get total page count
        total_pages = 0
        for attr in ("num_pages", "page_count", "pages"):
            if hasattr(doc, attr):
                val = getattr(doc, attr)
                total_pages = val() if callable(val) else (len(val) if hasattr(val, "__len__") else int(val or 0))
                if total_pages > 0:
                    break

        elements: List[DocumentElement] = []
        figure_counter = 0

        # Import Docling item types
        from docling_core.types.doc import PictureItem, TableItem, TextItem

        for item, level in doc.iterate_items():
            elem_id = uuid.uuid4().hex[:8]
            page, bbox = _get_page_and_bbox(item)

            # ── Table ────────────────────────────────────────
            if isinstance(item, TableItem):
                try:
                    table_md = item.export_to_markdown()
                except Exception:
                    table_md = getattr(item, "text", str(item)) or ""

                row_count, col_count, headers = _parse_table_markdown(table_md)

                elements.append(
                    DocumentElement(
                        id=elem_id,
                        type=ElementType.TABLE,
                        content=table_md,
                        page=page,
                        level=level,
                        bbox=bbox,
                        table_data=TableData(
                            raw_markdown=table_md,
                            row_count=row_count,
                            col_count=col_count,
                            headers=headers,
                        ),
                        metadata={"docling_level": level},
                    )
                )

            # ── Figure / Picture ─────────────────────────────
            elif isinstance(item, PictureItem):
                figure_counter += 1
                image_path = self._save_figure(item, doc, figure_counter, page)

                caption_text = ""
                for attr in ("caption_text", "caption"):
                    val = getattr(item, attr, None)
                    if val:
                        if not callable(val):
                            caption_text = str(val)
                        else:
                            try:
                                caption_text = str(val(doc))
                            except TypeError:
                                caption_text = str(val())
                        break
                if not caption_text:
                    caption_text = getattr(item, "text", "") or ""

                elements.append(
                    DocumentElement(
                        id=elem_id,
                        type=ElementType.FIGURE,
                        content=caption_text or f"[Figure on page {page}]",
                        page=page,
                        level=level,
                        bbox=bbox,
                        figure_data=FigureData(
                            image_path=image_path,
                            caption=caption_text if caption_text else None,
                            page=page,
                        ),
                        metadata={"docling_level": level, "figure_index": figure_counter},
                    )
                )

            # ── Text (headings, paragraphs, list items, etc.) ─
            elif isinstance(item, TextItem):
                label_str = (
                    item.label.value
                    if hasattr(item.label, "value")
                    else str(item.label)
                )
                elem_type = _LABEL_MAP.get(label_str, ElementType.UNKNOWN)
                text = getattr(item, "text", str(item)) or ""

                # Determine heading level
                heading_level = None
                if elem_type == ElementType.TITLE:
                    heading_level = 0
                    elem_type = ElementType.HEADING
                elif elem_type == ElementType.HEADING:
                    heading_level = max(1, level)  # use docling's depth

                elements.append(
                    DocumentElement(
                        id=elem_id,
                        type=elem_type,
                        content=text,
                        page=page,
                        level=heading_level,
                        bbox=bbox,
                        metadata={"docling_level": level, "docling_label": label_str},
                    )
                )

            # ── Fallback for unknown item types ──────────────
            else:
                text = getattr(item, "text", str(item)) or ""
                if text.strip():
                    elements.append(
                        DocumentElement(
                            id=elem_id,
                            type=ElementType.UNKNOWN,
                            content=text,
                            page=page,
                            level=level,
                            bbox=bbox,
                            metadata={"docling_level": level, "item_type": type(item).__name__},
                        )
                    )

        # Fallback: compute total_pages from element page numbers
        if total_pages == 0 and elements:
            total_pages = max(e.page for e in elements if e.page > 0)

        logger.info(f"Extracted {len(elements)} elements from {total_pages} pages")
        return elements, total_pages

    def _save_figure(self, item, doc, counter: int, page: int) -> Optional[str]:
        """Try to extract and save a figure image to disk."""
        if not self.images_dir:
            return None

        try:
            img = None
            # Try various ways Docling exposes images
            if hasattr(item, "image") and item.image is not None:
                image_ref = item.image
                if hasattr(image_ref, "pil_image"):
                    img = image_ref.pil_image
                elif hasattr(image_ref, "tobytes"):
                    img = image_ref  # already PIL-like
            if img is None and hasattr(item, "get_image"):
                img = item.get_image(doc)

            if img is not None:
                fname = f"figure_{counter}_page_{page}.png"
                save_path = self.images_dir / fname
                img.save(str(save_path))
                logger.info(f"Saved figure: {fname}")
                return str(save_path)
        except Exception as e:
            logger.warning(f"Could not extract image on page {page}: {e}")

        return None
