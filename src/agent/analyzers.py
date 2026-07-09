"""
Analysis engines for the Tender Summarizer Agent (Map-Reduce Architecture).

Each analyzer:
  1. Retrieves up to 150 relevant chunks for its dimension via HybridRetriever
  2. Splits chunks into batches of 30
  3. MAP: Calls the LLM to extract facts per batch
  4. REDUCE: Calls the LLM to synthesize the facts into a final 2-3 page Markdown report
"""

import logging
import os
import time
from typing import Any, Dict, List, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from ..retriever import HybridRetriever
from .prompts import ANALYSIS_QUERIES, MAP_PROMPTS, REDUCE_PROMPTS

logger = logging.getLogger(__name__)

# ── Default organizational profile for strategic analysis ────
DEFAULT_ORG_PROFILE = """
Our organization is a mid-sized IT services and consulting company.
Strengths: Software development, system integration, cloud migration, data analytics.
Typical project sizes: 50 lakhs to 20 crore.
Target sectors: Government, PSU, Banking, Healthcare.
Certifications: ISO 9001, ISO 27001, CMMI Level 3.
Team size: ~200 engineers.
Weaknesses: Limited hardware procurement capability, no civil/construction expertise.
Risk appetite: Moderate — avoid projects with >30% subcontracting or heavy LD clauses.
"""

def _get_llm(model: Optional[str] = None, max_tokens: int = 4096) -> ChatOpenAI:
    """Create a ChatOpenAI instance configured via environment variables."""
    return ChatOpenAI(
        model=model or os.getenv("TEXT_MODEL", "gpt-4o-mini"),
        base_url=os.getenv("OPENAI_BASE_URL"),
        api_key=os.getenv("OPENAI_API_KEY"),
        temperature=0.1,
        max_tokens=max_tokens,
    )

def _format_chunks_for_map(chunks: List[Dict[str, Any]]) -> str:
    """Format retrieved chunks into a single context string with explicit Chunk IDs for citations."""
    parts = []
    for chunk in chunks:
        chunk_id = chunk.get("id", "Unknown")
        section = chunk.get("metadata", {}).get("section_path", "Unknown Section")
        page = chunk.get("metadata", {}).get("page_range", "?")
        content = chunk.get("content", "")

        parent = chunk.get("parent")
        parent_text = ""
        if parent and parent.get("content"):
            parent_text = f"\n  [Parent section context]: {parent['content'][:500]}..."

        parts.append(
            f"--- Chunk ID: {chunk_id} [Section: {section}] [Page: {page}] ---\n"
            f"{content}{parent_text}\n"
        )
    return "\n".join(parts) if parts else "(No relevant context found.)"

def _run_map_reduce_analysis(
    retriever: HybridRetriever,
    dimension: str,
    extra_context: str = "",
    model: Optional[str] = None,
) -> Optional[str]:
    """
    Map-Reduce analysis runner:
      1. Retrieve ~150 chunks
      2. Split into batches of 30
      3. Map: Extract raw facts with citations
      4. Reduce: Synthesize into final Markdown report
    """
    queries = ANALYSIS_QUERIES.get(dimension, [])
    map_prompt = MAP_PROMPTS.get(dimension, "Extract facts from the context.")
    reduce_prompt = REDUCE_PROMPTS.get(dimension, "Synthesize these facts into a Markdown report.")

    # Step 1: Retrieve (targeting up to 150 chunks total across queries)
    # If 3 queries, n_per_query=50 gives up to 150 unique chunks
    chunks = retriever.retrieve_for_dimension(
        dimension=dimension,
        queries=queries,
        n_per_query=50,
        expand_parents=True,
    )

    if not chunks:
        logger.warning(f"No chunks retrieved for dimension: {dimension}")
        return None

    # Step 2: Batching
    batch_size = 30
    batches = [chunks[i:i + batch_size] for i in range(0, len(chunks), batch_size)]
    
    map_llm = _get_llm(model, max_tokens=4096)
    reduce_llm = _get_llm(model, max_tokens=8192)
    raw_facts = []

    # Step 3: MAP Phase (Sequential to avoid massive burst rate-limiting)
    logger.info(f"[{dimension}] Starting MAP phase across {len(batches)} batches ({len(chunks)} chunks total)")
    for i, batch in enumerate(batches, 1):
        context = _format_chunks_for_map(batch)
        if extra_context:
            context += f"\n\n--- Additional Context ---\n{extra_context}\n"
            
        messages = [
            SystemMessage(content=map_prompt),
            HumanMessage(content=f"TENDER DOCUMENT CONTEXT (Batch {i}/{len(batches)}):\n\n{context}\n\nExtract facts with citations."),
        ]
        
        try:
            # Retry logic could be added here if needed
            response = map_llm.invoke(messages)
            raw_facts.append(response.content)
            logger.debug(f"[{dimension}] Map batch {i}/{len(batches)} complete.")
        except Exception as e:
            logger.error(f"[{dimension}] MAP LLM call failed for batch {i}: {e}", exc_info=True)
            # If map fails, we just skip this batch to allow partial progress
            continue

    if not raw_facts:
        logger.error(f"[{dimension}] All MAP calls failed. Cannot reduce.")
        return None

    # Step 4: REDUCE Phase
    logger.info(f"[{dimension}] Starting REDUCE phase...")
    combined_facts = "\n\n".join([f"### RAW FACTS BATCH {i+1}:\n{facts}" for i, facts in enumerate(raw_facts)])
    
    reduce_messages = [
        SystemMessage(content=reduce_prompt),
        HumanMessage(content=f"EXTRACTED RAW FACTS:\n\n{combined_facts}\n\nSynthesize the final report. PRESERVE CITATIONS."),
    ]
    
    try:
        final_response = reduce_llm.invoke(reduce_messages)
        logger.info(f"✓ {dimension} Map-Reduce complete")
        return final_response.content
    except Exception as e:
        logger.error(f"[{dimension}] REDUCE LLM call failed: {e}", exc_info=True)
        return None


# ══════════════════════════════════════════════════════════════
#  Individual Analyzer Functions
# ══════════════════════════════════════════════════════════════

def analyze_exec_summary(retriever: HybridRetriever, model: Optional[str] = None) -> Optional[str]:
    return _run_map_reduce_analysis(retriever, "exec_summary", model=model)

def analyze_eligibility(retriever: HybridRetriever, model: Optional[str] = None) -> Optional[str]:
    return _run_map_reduce_analysis(retriever, "eligibility", model=model)

def analyze_technical(retriever: HybridRetriever, model: Optional[str] = None) -> Optional[str]:
    return _run_map_reduce_analysis(retriever, "technical", model=model)

def analyze_financial(retriever: HybridRetriever, model: Optional[str] = None) -> Optional[str]:
    return _run_map_reduce_analysis(retriever, "financial", model=model)

def analyze_legal(retriever: HybridRetriever, model: Optional[str] = None) -> Optional[str]:
    return _run_map_reduce_analysis(retriever, "legal", model=model)

def analyze_compliance(retriever: HybridRetriever, model: Optional[str] = None) -> Optional[str]:
    return _run_map_reduce_analysis(retriever, "compliance", model=model)

def analyze_timeline(retriever: HybridRetriever, model: Optional[str] = None) -> Optional[str]:
    return _run_map_reduce_analysis(retriever, "timeline", model=model)

def analyze_risk(retriever: HybridRetriever, model: Optional[str] = None) -> Optional[str]:
    return _run_map_reduce_analysis(retriever, "risk", model=model)

def analyze_strategic(
    retriever: HybridRetriever,
    org_profile: Optional[str] = None,
    model: Optional[str] = None,
) -> Optional[str]:
    profile = org_profile or DEFAULT_ORG_PROFILE
    extra = f"ORGANIZATIONAL PROFILE:\n{profile}"
    return _run_map_reduce_analysis(retriever, "strategic", extra_context=extra, model=model)
