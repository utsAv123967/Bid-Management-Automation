"""
Main pipeline orchestrating all processing stages.

Stages:
    1. PDF Parsing (Docling)
    2. Noise Filtering
    3. Logical Reconstruction (cross-page merging)
    4. Section Hierarchy Construction
    5. Visual Understanding (Ollama — table summaries + figure descriptions)
    6. Output Rendering (JSON + Markdown)
"""

import logging
import time
from pathlib import Path
from typing import Optional

from .chunker import SemanticChunker
from .hierarchy_builder import HierarchyBuilder
from .merger import LogicalMerger
from .models import ElementType, ProcessedDocument
from .noise_filter import NoiseFilter
from .output_renderer import OutputRenderer
from .parser import DoclingParser
from .retriever import HybridRetriever
from .understanding import CloudUnderstanding
from .vector_store import VectorStore

logger = logging.getLogger(__name__)


class TenderPipeline:
    """End-to-end tender document processing pipeline."""

    def __init__(
        self,
        text_model: str = "gpt-4o-mini",
        vision_model: str = "gpt-4o-mini",
        skip_understanding: bool = False,
        skip_table_summary: bool = False,
        skip_image_summary: bool = False,
        skip_vectorization: bool = False,
        fast_mode: bool = False,
        max_workers: int = 1,
    ):
        self.skip_understanding = skip_understanding
        self.skip_table_summary = skip_table_summary
        self.skip_image_summary = skip_image_summary
        self.skip_vectorization = skip_vectorization
        self.fast_mode = fast_mode
        self.cloud_api = CloudUnderstanding(
            text_model=text_model,
            vision_model=vision_model,
            max_workers=max_workers,
        )

    def process(
        self, pdf_path: str, output_dir: Optional[str] = None
    ) -> ProcessedDocument:
        """
        Process a tender PDF through all stages.

        Args:
            pdf_path: Path to the input PDF file.
            output_dir: Directory for output files.
                        Defaults to output/<pdf_stem>/.

        Returns:
            ProcessedDocument with the full parsed and structured document.
        """
        pdf_path = Path(pdf_path)
        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF not found: {pdf_path}")

        if output_dir is None:
            output_dir = Path("output") / pdf_path.stem
        else:
            output_dir = Path(output_dir)

        output_dir.mkdir(parents=True, exist_ok=True)
        images_dir = output_dir / "images"

        total_start = time.time()
        timings = {}

        # ═══════════════════════════════════════════════════════
        #  Stage 1 — Parse PDF
        # ═══════════════════════════════════════════════════════
        print(f"\n{'='*60}")
        print(f"  TENDER INTELLIGENCE PIPELINE")
        print(f"  Source: {pdf_path.name}")
        if self.fast_mode:
            print(f"  ⚡ FAST MODE (OCR disabled, fast table detection)")
        total_stages = 6
        if self.skip_understanding:
            total_stages -= 1
        if self.skip_vectorization:
            total_stages -= 1
        print(f"{'='*60}")

        print("\n📄 Stage 1: Parsing PDF with Docling...")
        t = time.time()
        parser = DoclingParser(images_dir=images_dir, fast_mode=self.fast_mode)
        elements, total_pages = parser.parse(str(pdf_path))
        timings["parsing"] = round(time.time() - t, 1)
        print(
            f"   ✓ Extracted {len(elements)} elements "
            f"from {total_pages} pages ({timings['parsing']}s)"
        )

        # Quick element breakdown
        type_counts = {}
        for e in elements:
            type_counts[e.type.value] = type_counts.get(e.type.value, 0) + 1
        for t_name, t_count in sorted(type_counts.items()):
            print(f"     {t_name}: {t_count}")

        # ═══════════════════════════════════════════════════════
        #  Stage 2 — Noise Filtering
        # ═══════════════════════════════════════════════════════
        print("\n🧹 Stage 2: Filtering noise elements...")
        t = time.time()
        original_count = len(elements)
        elements = NoiseFilter().filter(elements)
        timings["noise_filter"] = round(time.time() - t, 1)
        removed = original_count - len(elements)
        print(
            f"   ✓ Removed {removed} noise elements, "
            f"{len(elements)} remaining ({timings['noise_filter']}s)"
        )

        # ═══════════════════════════════════════════════════════
        #  Stage 3 — Logical Reconstruction
        # ═══════════════════════════════════════════════════════
        print("\n🔗 Stage 3: Merging cross-page elements...")
        t = time.time()
        elements = LogicalMerger().merge_all(elements)
        timings["merging"] = round(time.time() - t, 1)
        merged_count = sum(1 for e in elements if e.is_merged)
        print(
            f"   ✓ {merged_count} elements merged across page boundaries "
            f"({timings['merging']}s)"
        )

        # ═══════════════════════════════════════════════════════
        #  Stage 4 — Section Hierarchy
        # ═══════════════════════════════════════════════════════
        print("\n🌳 Stage 4: Building section hierarchy...")
        t = time.time()
        section_tree = HierarchyBuilder().build(elements)
        timings["hierarchy"] = round(time.time() - t, 1)
        section_count = self._count_sections(section_tree)
        print(
            f"   ✓ Built tree with {section_count} sections "
            f"({timings['hierarchy']}s)"
        )

        # ═══════════════════════════════════════════════════════
        #  Stage 5 — Visual Understanding (Ollama)
        # ═══════════════════════════════════════════════════════
        table_summaries = 0
        figure_descriptions = 0

        if self.skip_understanding:
            print("\n⏩ Stage 5: Skipped AI understanding (--skip-understanding)")
            timings["understanding"] = 0.0
        else:
            print(f"\n🧠 Stage 5: AI understanding (Cloud API, max_workers={self.cloud_api.max_workers})...")
            if self.cloud_api.is_available():
                print(f"   API Key found. Models: Text={self.cloud_api.text_model}, Vision={self.cloud_api.vision_model}")

                t = time.time()
                table_summaries, figure_descriptions = (
                    self.cloud_api.process_section_tree(
                        section_tree,
                        skip_table_summary=self.skip_table_summary,
                        skip_image_summary=self.skip_image_summary,
                        progress_callback=lambda msg: print(f"   {msg}"),
                    )
                )
                timings["understanding"] = round(time.time() - t, 1)
                print(
                    f"   ✓ {table_summaries} tables summarized, "
                    f"{figure_descriptions} figures described "
                    f"({timings['understanding']}s)"
                )
            else:
                print("   ⚠ OPENAI_API_KEY not found in environment.")
                print("   → Please set it in your .env file.")
                timings["understanding"] = 0.0

        # ═══════════════════════════════════════════════════════
        #  Stage 6 — Chunking & Vectorization (Qdrant + Hybrid)
        # ═══════════════════════════════════════════════════════
        chunk_counts = {"micro": 0, "table": 0, "figure": 0, "section": 0}
        total_chunks = 0
        self.retriever = None  # will be set if vectorization succeeds

        if self.skip_vectorization:
            print("\n⏩ Stage 6: Skipped vectorization (--skip-vectorization)")
            timings["chunking"] = 0.0
            timings["vectorization"] = 0.0
        else:
            print("\n🧩 Stage 6: Chunking & vectorization...")

            # 6a — Chunk
            t = time.time()
            chunker = SemanticChunker()
            chunks = chunker.chunk_document(section_tree, source_file=pdf_path.name)
            timings["chunking"] = round(time.time() - t, 1)

            for c in chunks:
                chunk_counts[c.chunk_type] = chunk_counts.get(c.chunk_type, 0) + 1
            total_chunks = len(chunks)

            counts_str = ", ".join(
                f"{v} {k}" for k, v in sorted(chunk_counts.items()) if v > 0
            )
            print(f"   ✓ {total_chunks} chunks created ({counts_str}) ({timings['chunking']}s)")

            # 6b — Vectorize with Qdrant (local, hybrid dense+sparse)
            t = time.time()
            vector_db_dir = output_dir / "vector_db"
            try:
                store = VectorStore(
                    persist_dir=str(vector_db_dir),
                    collection_name=pdf_path.stem,
                )
                indexed = store.index_chunks(chunks)
                timings["vectorization"] = round(time.time() - t, 1)
                print(
                    f"   ✓ {indexed} chunks indexed into Qdrant "
                    f"(dense + sparse) ({timings['vectorization']}s)"
                )

                # Show vector store stats
                vs_stats = store.get_stats()
                clause_count = vs_stats.get("clause_index_entries", 0)
                print(f"   📁 Vector DB: {vector_db_dir.resolve()}")
                print(f"   🔑 Clause index: {clause_count} entries")

                # Build the hybrid retriever for downstream agents
                self.retriever = HybridRetriever(store)
                print("   ✓ Hybrid retriever ready (dense + sparse + clause lookup)")

            except Exception as e:
                timings["vectorization"] = round(time.time() - t, 1)
                print(f"   ⚠ Vectorization failed: {e}")
                print("   → Install dependencies: pip install qdrant-client fastembed")

        # ═══════════════════════════════════════════════════════
        #  Compute Stats & Build Document
        # ═══════════════════════════════════════════════════════
        stats = {
            "total_pages": total_pages,
            "total_elements_after_filtering": len(elements),
            "sections": section_count,
            "headings": sum(1 for e in elements if e.type == ElementType.HEADING),
            "paragraphs": sum(1 for e in elements if e.type == ElementType.PARAGRAPH),
            "tables": sum(1 for e in elements if e.type == ElementType.TABLE),
            "figures": sum(1 for e in elements if e.type == ElementType.FIGURE),
            "list_items": sum(1 for e in elements if e.type == ElementType.LIST_ITEM),
            "merged_elements": merged_count,
            "noise_removed": removed,
            "table_summaries_generated": table_summaries,
            "figure_descriptions_generated": figure_descriptions,
            "total_chunks": total_chunks,
            "chunks_by_type": chunk_counts,
            "timings_seconds": timings,
            "total_time_seconds": round(time.time() - total_start, 1),
        }

        doc = ProcessedDocument(
            filename=pdf_path.name,
            total_pages=total_pages,
            section_tree=section_tree,
            raw_elements=elements,
            stats=stats,
        )

        # ═══════════════════════════════════════════════════════
        #  Render Outputs
        # ═══════════════════════════════════════════════════════
        print("\n📝 Rendering output files...")
        outputs = OutputRenderer().render_all(doc, output_dir)

        total_time = round(time.time() - total_start, 1)
        print(f"\n{'='*60}")
        print(f"  ✅ PROCESSING COMPLETE — {total_time}s")
        print(f"{'='*60}")
        print(f"  📁 Output: {output_dir.resolve()}")
        for name, path in outputs.items():
            print(f"     📄 {name}: {Path(path).name}")
        print()

        return doc

    @staticmethod
    def _count_sections(node) -> int:
        count = len(node.children)
        for child in node.children:
            count += TenderPipeline._count_sections(child)
        return count
