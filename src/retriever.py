"""
Hybrid retriever for the Tender Intelligence Pipeline.

Sits on top of VectorStore and provides the full retrieval pipeline:

    Query → Clause Check → Hybrid Search → Parent Expansion → Results

Features:
  - Clause reference detection and direct lookup (bypasses vector search)
  - Hybrid search (dense + sparse via VectorStore)
  - Domain-tag metadata filtering
  - Small-to-big parent chunk expansion for richer LLM context
  - Configurable result limits
"""

import logging
import re
from typing import Any, Dict, List, Optional

from .vector_store import VectorStore

logger = logging.getLogger(__name__)


class HybridRetriever:
    """
    Unified retrieval interface for the Tender Intelligence Pipeline.

    Automatically detects whether a query references a specific clause
    (e.g., "Clause 4.2") and performs a direct lookup.  Otherwise runs
    hybrid (dense + sparse) search with optional parent chunk expansion.

    Usage:
        retriever = HybridRetriever(store)
        results = retriever.retrieve("What is the EMD amount?")
        results = retriever.retrieve(
            "eligibility criteria",
            domain_tags=["eligibility", "financial"],
            expand_parents=True,
        )
    """

    # Regex to detect clause-like references in queries
    _CLAUSE_QUERY_RE = re.compile(
        r"""
        (?:clause|section|article|annexure|appendix|schedule)
        \s*[\-:]?\s*
        (\d+(?:\.\d+)*)
        """,
        re.IGNORECASE | re.VERBOSE,
    )

    def __init__(
        self,
        store: VectorStore,
        default_n_results: int = 10,
    ):
        """
        Args:
            store:              An initialised VectorStore instance.
            default_n_results:  Default number of results to return.
        """
        self.store = store
        self.default_n = default_n_results

    # ══════════════════════════════════════════════════════════
    #  Main Entry Point
    # ══════════════════════════════════════════════════════════

    def retrieve(
        self,
        query: str,
        n_results: Optional[int] = None,
        chunk_type: Optional[str] = None,
        domain_tags: Optional[List[str]] = None,
        expand_parents: bool = True,
        mode: str = "hybrid",
    ) -> List[Dict[str, Any]]:
        """
        Retrieve chunks relevant to *query*.

        Pipeline:
            1. Check for clause references → direct lookup
            2. Hybrid search (or dense/sparse only)
            3. Optionally expand micro chunks to parent section chunks

        Args:
            query:          Natural language query.
            n_results:      Max results (default: self.default_n).
            chunk_type:     Filter by chunk type.
            domain_tags:    Filter by domain tags (e.g. ["eligibility"]).
            expand_parents: If True, attach parent section to each result.
            mode:           "hybrid" (default), "dense", or "sparse".

        Returns:
            List of result dicts, each with keys:
              id, content, metadata, score, parent (optional).
        """
        n = n_results or self.default_n

        # ── Step 1: Clause direct-lookup ─────────────────────
        clause_match = self._CLAUSE_QUERY_RE.search(query)
        if clause_match:
            clause_results = self.store.lookup_clause(
                clause_match.group(0)
            )
            if clause_results:
                logger.info(
                    f"Clause lookup hit: '{clause_match.group(0)}' "
                    f"→ {len(clause_results)} chunks"
                )
                # Still run vector search too, but prioritise clause results
                vector_results = self.store.search(
                    query,
                    n_results=n,
                    chunk_type=chunk_type,
                    mode=mode,
                )
                combined = self._merge_clause_and_vector(
                    clause_results, vector_results, n
                )
                if expand_parents:
                    combined = self._expand_parents(combined)
                return combined

        # ── Step 2: Vector search ────────────────────────────
        results = self.store.search(
            query,
            n_results=n,
            chunk_type=chunk_type,
            mode=mode,
        )

        # ── Step 3: Domain-tag post-filter ───────────────────
        if domain_tags:
            results = self._filter_by_domain_tags(results, domain_tags)

        # ── Step 4: Parent expansion ─────────────────────────
        if expand_parents:
            results = self._expand_parents(results)

        return results

    # ── Targeted retrieval for summarizer ─────────────────────

    def retrieve_for_dimension(
        self,
        dimension: str,
        queries: List[str],
        n_per_query: int = 5,
        expand_parents: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Run multiple targeted queries for a single analysis dimension
        (used by the Summarizer Agent).

        Deduplicates results across queries and returns a merged set.

        Args:
            dimension:    Name like "eligibility", "financial", etc.
            queries:      List of query strings for this dimension.
            n_per_query:  Results per individual query.
            expand_parents: Whether to expand to parent sections.

        Returns:
            Deduplicated, merged result list.
        """
        all_results: Dict[str, Dict[str, Any]] = {}

        for q in queries:
            results = self.retrieve(
                q,
                n_results=n_per_query,
                domain_tags=[dimension] if dimension else None,
                expand_parents=expand_parents,
            )
            for r in results:
                if r["id"] not in all_results:
                    all_results[r["id"]] = r

        merged = sorted(
            all_results.values(),
            key=lambda x: x.get("score", 0),
            reverse=True,
        )
        logger.info(
            f"Dimension '{dimension}': {len(queries)} queries "
            f"→ {len(merged)} unique chunks"
        )
        return merged

    # ══════════════════════════════════════════════════════════
    #  Internal Helpers
    # ══════════════════════════════════════════════════════════

    def _expand_parents(
        self, results: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        For each non-section result, fetch and attach the parent section
        chunk.  This is the 'small-to-big' retrieval pattern.
        """
        expanded = []
        seen_parents: Dict[str, Dict[str, Any]] = {}

        for r in results:
            ctype = r.get("metadata", {}).get("chunk_type", "")
            if ctype == "section":
                r["parent"] = None
                expanded.append(r)
                continue

            section_id = r.get("metadata", {}).get("section_id", "")
            if section_id and section_id not in seen_parents:
                parent = self.store.get_parent_section(r)
                seen_parents[section_id] = parent

            r["parent"] = seen_parents.get(section_id)
            expanded.append(r)

        return expanded

    @staticmethod
    def _filter_by_domain_tags(
        results: List[Dict[str, Any]],
        required_tags: List[str],
    ) -> List[Dict[str, Any]]:
        """
        Post-filter results to keep only those whose section_path or
        content contains at least one of the required domain keywords.

        This is a lightweight content-based filter rather than a strict
        metadata match because domain_tags may not be stored in the
        payload for every chunk.
        """
        # Build a combined keyword set from the TENDER_DOMAIN_TAGS mapping
        from .chunker import SemanticChunker  # avoid circular at module level

        filtered = []
        for r in results:
            searchable = (
                r.get("metadata", {}).get("section_path", "")
                + " "
                + r.get("content", "")
            ).lower()
            # Keep if any required tag keyword appears in the text
            if any(tag.lower() in searchable for tag in required_tags):
                filtered.append(r)

        return filtered if filtered else results  # fallback to unfiltered

    @staticmethod
    def _merge_clause_and_vector(
        clause_results: List[Dict[str, Any]],
        vector_results: List[Dict[str, Any]],
        n: int,
    ) -> List[Dict[str, Any]]:
        """
        Merge clause-lookup results (high priority) with vector search
        results, deduplicating by chunk ID.
        """
        seen = set()
        merged = []

        # Clause results first (boosted)
        for r in clause_results:
            r["score"] = r.get("score", 1.0) + 0.5  # boost
            if r["id"] not in seen:
                merged.append(r)
                seen.add(r["id"])

        # Then vector results
        for r in vector_results:
            if r["id"] not in seen:
                merged.append(r)
                seen.add(r["id"])

        return merged[:n]
