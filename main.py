"""
CLI entry point for the Tender Intelligence Pipeline.

Usage:
    python main.py <path_to_pdf>
    python main.py tender.pdf --output results/
    python main.py tender.pdf --text-model mistral --vision-model llava
    python main.py tender.pdf --skip-understanding
    python main.py tender.pdf -v  # verbose/debug logging
"""

import argparse
import logging
import os
import sys

from dotenv import load_dotenv

# Load environment variables from .env if present
load_dotenv()

# Ensure UTF-8 output on Windows for emojis
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# Fix HuggingFace symlink permission error on Windows
os.environ["HF_HUB_DISABLE_SYMLINKS"] = "1"
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"

def main():
    parser = argparse.ArgumentParser(
        description="Tender Intelligence Pipeline — Extract structure from tender PDFs",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py document.pdf
  python main.py document.pdf -o results/
  python main.py document.pdf --text-model mistral --vision-model llava
  python main.py document.pdf --skip-understanding
  python main.py document.pdf -v
        """,
    )

    parser.add_argument("pdf", help="Path to the tender PDF file")
    parser.add_argument(
        "--output", "-o",
        help="Output directory (default: output/<pdf_name>/)",
    )
    parser.add_argument(
        "--text-model",
        default=os.getenv("TEXT_MODEL", "gpt-4o-mini"),
        help="Model for table summaries (default: from .env or gpt-4o-mini)",
    )
    parser.add_argument(
        "--vision-model",
        default=os.getenv("VISION_MODEL", "gpt-4o-mini"),
        help="Vision model for image descriptions (default: from .env or gpt-4o-mini)",
    )
    parser.add_argument(
        "--max-workers",
        type=int,
        default=int(os.getenv("MAX_WORKERS", "1")),
        help="Max parallel API calls for understanding stage (default: 1)",
    )
    parser.add_argument(
        "--skip-understanding",
        action="store_true",
        help="Skip the Ollama AI understanding stage",
    )
    parser.add_argument(
        "--skip-table-summary",
        action="store_true",
        help="Skip AI summarization for tables",
    )
    parser.add_argument(
        "--skip-image-summary",
        action="store_true",
        help="Skip AI description for images/figures",
    )
    parser.add_argument(
        "--skip-vectorization",
        action="store_true",
        help="Skip chunking and ChromaDB vectorization (stages 1-5 only)",
    )
    parser.add_argument(
        "--fast",
        action="store_true",
        help="Fast mode: skip OCR (use embedded text), use fast table detection. "
             "Best for digitally-created PDFs (not scanned).",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable debug-level logging",
    )
    parser.add_argument(
        "--summarize",
        action="store_true",
        help="Run the Stage 8 Summarizer Agent after processing",
    )
    parser.add_argument(
        "--summarizer-model",
        default=os.getenv("SUMMARIZER_MODEL"),
        help="LLM model for the summarizer (default: same as TEXT_MODEL)",
    )
    parser.add_argument(
        "--org-profile",
        default=None,
        help="Path to a text file with your organization's profile for strategic analysis",
    )
    parser.add_argument(
        "--summarize-only",
        action="store_true",
        help="Skip stages 1-7 and only run the summarizer using an existing vector database",
    )

    args = parser.parse_args()

    # Configure logging
    log_level = logging.DEBUG if args.verbose else logging.WARNING
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    if args.summarize_only:
        # Fast path for summarize-only
        from pathlib import Path
        output_path = args.output or str(Path("output") / Path(args.pdf).stem)
        vector_db_dir = Path(output_path) / "vector_db"
        if not vector_db_dir.exists():
            print(f"\n❌ Error: Vector DB not found at {vector_db_dir}. Please run the full pipeline first.", file=sys.stderr)
            sys.exit(1)
            
        from src.vector_store import VectorStore
        from src.retriever import HybridRetriever
        from src.agent.summarizer import TenderSummarizer
        
        print(f"\n{'='*60}")
        print(f"  STAGE 8: TENDER SUMMARIZER AGENT (Standalone)")
        print(f"{'='*60}")
        
        store = VectorStore(persist_dir=str(vector_db_dir), collection_name=Path(args.pdf).stem)
        retriever = HybridRetriever(store)
        
        org_profile = None
        if args.org_profile:
            try:
                with open(args.org_profile, "r", encoding="utf-8") as f:
                    org_profile = f.read()
            except Exception as e:
                print(f"\n⚠ Could not read org profile: {e}", file=sys.stderr)
                
        summarizer = TenderSummarizer(
            retriever=retriever,
            model=args.summarizer_model,
            org_profile=org_profile,
        )
        report_path = summarizer.run(
            source_filename=Path(args.pdf).name,
            output_dir=output_path,
            progress_callback=lambda msg: print(msg),
        )
        print(f"\n  📄 Report: {report_path}")
        sys.exit(0)

    # Run pipeline
    from src.pipeline import TenderPipeline

    pipeline = TenderPipeline(
        text_model=args.text_model,
        vision_model=args.vision_model,
        skip_understanding=args.skip_understanding,
        skip_table_summary=args.skip_table_summary,
        skip_image_summary=args.skip_image_summary,
        skip_vectorization=args.skip_vectorization,
        fast_mode=args.fast,
        max_workers=args.max_workers,
    )

    try:
        pipeline.process(args.pdf, output_dir=args.output)
    except FileNotFoundError as e:
        print(f"\n❌ Error: {e}", file=sys.stderr)
        sys.exit(1)
    except ImportError as e:
        print(f"\n❌ Missing dependency: {e}", file=sys.stderr)
        print("   Install with: pip install -r requirements.txt", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n\n⚠ Interrupted by user.", file=sys.stderr)
        sys.exit(130)
    except Exception as e:
        print(f"\n❌ Error: {e}", file=sys.stderr)
        if args.verbose:
            import traceback
            traceback.print_exc()
        else:
            print("   Run with -v for full traceback.", file=sys.stderr)
        sys.exit(1)

    # ── Stage 8: Summarizer Agent (optional) ─────────────────
    if args.summarize:
        if pipeline.retriever is None:
            print("\n❌ Cannot run summarizer: vectorization was skipped or failed.", file=sys.stderr)
            sys.exit(1)

        from src.agent.summarizer import TenderSummarizer

        org_profile = None
        if args.org_profile:
            try:
                with open(args.org_profile, "r", encoding="utf-8") as f:
                    org_profile = f.read()
            except Exception as e:
                print(f"\n⚠ Could not read org profile: {e}", file=sys.stderr)

        output_path = args.output or str(Path("output") / Path(args.pdf).stem)

        print(f"\n{'='*60}")
        print(f"  STAGE 8: TENDER SUMMARIZER AGENT")
        print(f"{'='*60}")

        summarizer = TenderSummarizer(
            retriever=pipeline.retriever,
            model=args.summarizer_model,
            org_profile=org_profile,
        )
        report_path = summarizer.run(
            source_filename=Path(args.pdf).name,
            output_dir=output_path,
            progress_callback=lambda msg: print(msg),
        )
        print(f"\n  📄 Report: {report_path}")


if __name__ == "__main__":
    main()
