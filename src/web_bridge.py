"""
Bridge commands used by the Next.js API routes.

Commands:
  process  -> run extraction pipeline + selected analyses
  chat     -> run retrieval-grounded Q&A for a processed run
  files    -> list previewable files for a run directory
"""

import argparse
import contextlib
import io
import json
import os
import sys
from pathlib import Path
from typing import Dict, List
from dotenv import load_dotenv

load_dotenv(override=True)
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

from src.agent.chatbot import answer_question
from src.agent.memory import ConversationMemory
from src.agent.summarizer import TenderSummarizer
from src.pipeline import TenderPipeline
from src.retriever import HybridRetriever
from src.vector_store import VectorStore


_PREVIEWABLE_EXTS = {".md"}


def _safe_run_dir(path_str: str) -> Path:
    path = Path(path_str).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


def _list_files(run_dir: Path) -> List[Dict[str, str]]:
    output: List[Dict[str, str]] = []
    for file_path in sorted(run_dir.rglob("*")):
        if file_path.is_file() and file_path.suffix.lower() in _PREVIEWABLE_EXTS:
            output.append(
                {
                    "relative": str(file_path.relative_to(run_dir)).replace("\\", "/"),
                    "name": file_path.name,
                    "abs": str(file_path),
                    "ext": file_path.suffix.lower(),
                }
            )
    return output


def process_document(
    pdf_path: str,
    run_dir: str,
    dimensions_json: str,
    fast_mode: bool,
    skip_tables: bool = False,
    skip_images: bool = False,
) -> Dict:
    source_pdf = Path(pdf_path).resolve()
    target_dir = _safe_run_dir(run_dir)

    selected_dimensions: List[str] = json.loads(dimensions_json) if dimensions_json else ["exec_summary"]

    capture = io.StringIO()
    pipeline = TenderPipeline(
        skip_understanding=False,
        skip_table_summary=skip_tables,
        skip_image_summary=skip_images,
        skip_vectorization=False,
        fast_mode=fast_mode,
        max_workers=1,
    )

    with contextlib.redirect_stdout(capture):
        pipeline.process(str(source_pdf), output_dir=str(target_dir))

    summary_path = ""
    if pipeline.retriever is not None and selected_dimensions:
        summarizer = TenderSummarizer(
            retriever=pipeline.retriever,
            model=os.getenv("SUMMARIZER_MODEL")
        )
        summary_path = summarizer.run(
            source_filename=source_pdf.name,
            output_dir=str(target_dir),
            selected_dimensions=selected_dimensions,
            report_filename="selected_analysis_report.md",
        )

    return {
        "doc_name": source_pdf.name,
        "run_dir": str(target_dir),
        "vector_db_dir": str(target_dir / "vector_db"),
        "collection_name": source_pdf.stem,
        "summary_path": summary_path,
        "log": capture.getvalue(),
        "files": _list_files(target_dir),
    }


def chat_with_document(
    vector_db_dir: str,
    collection_name: str,
    question: str,
    memory_json: str,
) -> Dict:
    memory_data = json.loads(memory_json) if memory_json else None
    memory = ConversationMemory.from_dict(memory_data)

    store = VectorStore(persist_dir=vector_db_dir, collection_name=collection_name)
    retriever = HybridRetriever(store)

    answer, retrieved, updated_memory = answer_question(
        retriever=retriever,
        question=question,
        memory=memory,
    )

    sources = []
    for item in retrieved:
        sources.append(
            {
                "id": item.get("id", ""),
                "section": item.get("metadata", {}).get("section_path", "Unknown Section"),
                "page": item.get("metadata", {}).get("page_range", "?"),
            }
        )

    return {
        "answer": answer,
        "sources": sources,
        "memory": updated_memory,
    }


def list_files_for_run(run_dir: str) -> Dict:
    target_dir = Path(run_dir).resolve()
    return {"files": _list_files(target_dir)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Web bridge for Next.js API routes")
    sub = parser.add_subparsers(dest="command", required=True)

    p_process = sub.add_parser("process")
    p_process.add_argument("--pdf", required=True)
    p_process.add_argument("--run-dir", required=True)
    p_process.add_argument("--dimensions", default='["exec_summary"]')
    p_process.add_argument("--fast-mode", action="store_true")
    p_process.add_argument("--skip-tables", action="store_true")
    p_process.add_argument("--skip-images", action="store_true")
    p_process.add_argument("--async-out", help="Path to write the output JSON (for detached execution)")

    p_chat = sub.add_parser("chat")
    p_chat.add_argument("--vector-db-dir", required=True)
    p_chat.add_argument("--collection-name", required=True)
    p_chat.add_argument("--question", required=True)
    p_chat.add_argument("--memory", default="{}")

    p_files = sub.add_parser("files")
    p_files.add_argument("--run-dir", required=True)

    args = parser.parse_args()

    try:
        if args.command == "process":
            payload = process_document(
                pdf_path=args.pdf,
                run_dir=args.run_dir,
                dimensions_json=args.dimensions,
                fast_mode=bool(args.fast_mode),
                skip_tables=bool(args.skip_tables),
                skip_images=bool(args.skip_images),
            )
        elif args.command == "chat":
            payload = chat_with_document(
                vector_db_dir=args.vector_db_dir,
                collection_name=args.collection_name,
                question=args.question,
                memory_json=args.memory,
            )
        else:
            payload = list_files_for_run(args.run_dir)

        # Output handling
        async_out = getattr(args, "async_out", None)
        if async_out:
            out_path = Path(async_out)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False)
        else:
            print(json.dumps(payload, ensure_ascii=False))

    except Exception as e:
        async_out = getattr(args, "async_out", None)
        if async_out:
            error_path = Path(async_out).parent / "error.json"
            with open(error_path, "w", encoding="utf-8") as f:
                json.dump({"error": str(e)}, f)
        else:
            raise


if __name__ == "__main__":
    main()
