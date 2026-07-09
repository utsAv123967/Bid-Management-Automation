"""
Tender Summarizer Agent — Orchestrates the multi-pass analysis workflow.

Runs all 9 analyzers sequentially (each doing its own targeted retrieval),
compiles results into a Markdown report, and saves it.

Usage:
    from src.agent.summarizer import TenderSummarizer
    summarizer = TenderSummarizer(retriever)
    report_path = summarizer.run(source_filename="tender.pdf", output_dir="output/tender")
"""

import concurrent.futures
import logging
import time
from pathlib import Path
from typing import List, Optional

from ..retriever import HybridRetriever
from .analyzers import (
    analyze_compliance,
    analyze_eligibility,
    analyze_exec_summary,
    analyze_financial,
    analyze_legal,
    analyze_risk,
    analyze_strategic,
    analyze_technical,
    analyze_timeline,
)
from .compiler import compile_report
from .schemas import FinalReportState

logger = logging.getLogger(__name__)


class TenderSummarizer:
    """
    Multi-pass Tender Summarizer Agent.

    Orchestrates 9 dimension-specific analyzers, each performing targeted
    retrieval from the vector store and structured LLM extraction.

    The final output is a comprehensive Markdown report saved to disk.
    """

    DIMENSIONS = [
        ("exec_summary", "📋 Executive Summary", analyze_exec_summary),
        ("eligibility", "✅ Eligibility Analysis", analyze_eligibility),
        ("technical", "🔧 Technical Scope", analyze_technical),
        ("financial", "💰 Financial Analysis", analyze_financial),
        ("legal", "⚖️ Legal & Contractual", analyze_legal),
        ("compliance", "📑 Compliance & Documentation", analyze_compliance),
        ("timeline", "📅 Timeline & Milestones", analyze_timeline),
        ("risk", "⚠️ Risk Assessment", analyze_risk),
    ]

    def __init__(
        self,
        retriever: HybridRetriever,
        model: Optional[str] = None,
        org_profile: Optional[str] = None,
    ):
        """
        Args:
            retriever:    Initialised HybridRetriever (from Stage 7).
            model:        LLM model name (defaults to env TEXT_MODEL).
            org_profile:  Organization profile text for strategic analysis.
        """
        self.retriever = retriever
        self.model = model
        self.org_profile = org_profile

    def run(
        self,
        source_filename: str = "",
        output_dir: Optional[str] = None,
        progress_callback=None,
        selected_dimensions: Optional[List[str]] = None,
        report_filename: str = "tender_analysis_report.md",
    ) -> str:
        """
        Execute all 9 analyzers and compile the final report.

        Args:
            source_filename:  Original PDF filename (for the report header).
            output_dir:       Directory to save the report. If None, returns
                              the Markdown string without saving.
            progress_callback: Optional callable(msg: str) for progress updates.

        Returns:
            Path to the saved report file, or the Markdown string if
            output_dir is None.
        """
        state = FinalReportState()
        total_start = time.time()
        selected = set(selected_dimensions) if selected_dimensions else None

        def _log(msg: str):
            if progress_callback:
                progress_callback(msg)
            logger.info(msg)

        if selected is None:
            _log("🚀 Starting Tender Summarizer Agent (9 dimensions, Map-Reduce)...\n")
        else:
            _log(
                f"🚀 Starting Tender Summarizer Agent ({len(selected)} selected dimensions, Map-Reduce)...\n"
            )

        def _run_dimension(dim_key, dim_label, analyzer_fn):
            _log(f"  Analyzing: {dim_label}...")
            t = time.time()
            try:
                if dim_key == "strategic":
                    result = analyzer_fn(self.retriever, org_profile=self.org_profile, model=self.model)
                else:
                    result = analyzer_fn(self.retriever, model=self.model)
                elapsed = round(time.time() - t, 1)
                status = "✓" if result else "⚠ No data"
                _log(f"    {status} {dim_label} ({elapsed}s)")
                return dim_key, result
            except Exception as e:
                elapsed = round(time.time() - t, 1)
                _log(f"    ✗ {dim_label} failed: {e} ({elapsed}s)")
                logger.error(f"Analyzer {dim_key} failed", exc_info=True)
                return dim_key, None

        all_tasks = self.DIMENSIONS + [
            ("strategic", "🏢 Strategic Alignment", analyze_strategic)
        ]
        if selected is not None:
            all_tasks = [task for task in all_tasks if task[0] in selected]

        if not all_tasks:
            raise ValueError("No analysis dimensions were selected.")

        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
            futures = [
                executor.submit(_run_dimension, dk, dl, af)
                for dk, dl, af in all_tasks
            ]
            for future in concurrent.futures.as_completed(futures):
                dim_key, result = future.result()
                setattr(state, dim_key, result)

        # ── Compile the report ───────────────────────────────
        _log("\n  📝 Compiling report...")
        report_md = compile_report(
            state,
            source_filename=source_filename,
            selected_dimensions=[task[0] for task in all_tasks],
        )

        total_elapsed = round(time.time() - total_start, 1)
        _log(f"\n✅ Summarizer complete — {total_elapsed}s total")

        # ── Save if output_dir provided ──────────────────────
        if output_dir:
            out_path = Path(output_dir)
            out_path.mkdir(parents=True, exist_ok=True)
            report_file = out_path / report_filename
            report_file.write_text(report_md, encoding="utf-8")
            _log(f"  📄 Report saved: {report_file.resolve()}")
            return str(report_file)

        return report_md
