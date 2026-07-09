"""
Enterprise Tender Chatbot — Retrieval-grounded conversational agent.

Features:
  - Intent classification (tender_query / follow_up / general)
  - 3-layer hybrid memory (sliding window + running summary + RAG)
  - Mandatory citations for tender-specific answers
  - General knowledge answers for non-tender questions
"""

import logging
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from ..retriever import HybridRetriever
from .memory import ConversationMemory

logger = logging.getLogger(__name__)

# ── Intent Classification ────────────────────────────────────

# Keywords that strongly signal a tender-specific question
_TENDER_KEYWORDS = re.compile(
    r"""
    \b(?:
        tender|bid|bidder|bidding|procurement|emd|earnest\s+money|
        pbg|performance\s+(?:bank\s+)?guarantee|security\s+deposit|
        eligibility|qualification|pre[\-\s]?qualification|
        clause|section|article|annexure|appendix|schedule|
        penalty|liquidated\s+damages|ld\b|forfeiture|
        scope\s+of\s+work|sow|deliverable|milestone|
        compliance|mandatory|requirement|specification|
        technical\s+(?:spec|evaluation|bid)|financial\s+(?:bid|evaluation)|
        warranty|guarantee|defect\s+liability|
        arbitration|dispute|jurisdiction|governing\s+law|
        subcontract|consortium|joint\s+venture|jv\b|
        corrigendum|addendum|amendment|
        make\s+in\s+india|msme|local\s+content|
        inspection|testing|acceptance|rejection|
        payment\s+(?:term|schedule|milestone)|
        price\s+variation|escalation|
        insurance|indemnity|force\s+majeure|
        (?:pre[\-\s]?bid|post[\-\s]?bid)\s+(?:conference|meeting)|
        submission\s+deadline|validity\s+period|
        (?:class[\-\s]?[iI]{1,3}|class[\-\s]?1|class[\-\s]?2)\s+(?:local\s+)?supplier|
        consignee|inspection\s+agency|paying\s+authority|
        gst|igst|customs\s+duty|hsncode|hsn|
        (?:fob|cif|ddp|incoterms)|
        e[\-\s]?(?:reverse\s+)?auction|e[\-\s]?ra\b|
        (?:this|the)\s+(?:tender|document|contract|bid|rfp|rfi)
    )\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

# Patterns that indicate a follow-up to the previous answer
_FOLLOWUP_PATTERNS = re.compile(
    r"""
    ^(?:
        (?:and|also|what\s+about|how\s+about|tell\s+me\s+more|
        explain\s+(?:more|further|that)|elaborate|
        can\s+you\s+(?:explain|clarify|expand)|
        what\s+(?:else|do\s+you\s+mean)|
        why\s+(?:is\s+that|so)|more\s+(?:details|info)|
        go\s+on|continue|yes|okay|ok\b|
        what\s+(?:about\s+)?(?:the|its?|their)|
        is\s+(?:there|it|that)|
        (?:anything|something)\s+else)
    )
    """,
    re.IGNORECASE | re.VERBOSE,
)


def classify_intent(question: str) -> str:
    """
    Classify user intent without an LLM call.

    Returns:
        "tender_query" — question about the tender document
        "follow_up"    — references prior conversation context
        "general"      — greeting, thanks, general knowledge
    """
    q = question.strip()

    # Very short messages that look like follow-ups
    if len(q) < 40 and _FOLLOWUP_PATTERNS.search(q):
        return "follow_up"

    # Contains tender-specific vocabulary
    if _TENDER_KEYWORDS.search(q):
        return "tender_query"

    # Short greetings / pleasantries
    if len(q) < 25 and re.match(
        r"^(?:hi|hello|hey|thanks|thank\s+you|bye|goodbye|good\s+(?:morning|evening|night)|ok|okay|sure|great|cool)\b",
        q,
        re.IGNORECASE,
    ):
        return "general"

    # Default: treat as tender query (safer — better to retrieve than miss)
    return "tender_query"


# ── Context Building ─────────────────────────────────────────

def _build_retrieval_context(results: List[Dict[str, Any]]) -> str:
    """Format retrieved chunks into a labeled context block with IDs for citations."""
    if not results:
        return ""

    blocks: List[str] = []
    for idx, item in enumerate(results, start=1):
        chunk_id = item.get("id", f"chunk_{idx}")
        section = item.get("metadata", {}).get("section_path", "Unknown Section")
        page = item.get("metadata", {}).get("page_range", "?")
        content = item.get("content", "")
        blocks.append(
            f"[Chunk {chunk_id}] [Section: {section}] [Page: {page}]\n{content}"
        )
    return "\n\n".join(blocks)


# ── System Prompts ───────────────────────────────────────────

_TENDER_SYSTEM_PROMPT = """\
You are a precise, expert tender analysis assistant. You help users understand \
government and corporate tender documents.

RULES:
1. Answer based on the Retrieved Tender Context provided below.
2. When stating a fact from the tender, ALWAYS cite the source using: \
<sub>[Source: Chunk <id>]</sub> format.
3. If the retrieved context does not contain enough information to answer, \
say "This information is not available in the retrieved tender context."
4. Be thorough and detailed in your answers. Use bullet points, tables, and \
structured formatting where appropriate.
5. If the user asks a follow-up, use both the conversation history and \
retrieved context to provide a coherent answer.
6. Never fabricate tender-specific details that are not in the context."""

_GENERAL_SYSTEM_PROMPT = """\
You are a helpful assistant embedded in a Tender Intelligence platform. \
The user is asking a general question that is not about a specific tender document.

RULES:
1. Answer the question naturally using your general knowledge.
2. Be friendly, professional, and concise.
3. If the question could be tender-related, mention that you can help with \
specific tender analysis if they upload a document.
4. Do NOT fabricate any tender-specific information."""


# ── Main Answer Function ────────────────────────────────────

def _get_llm(model: Optional[str] = None, max_tokens: int = 2048) -> ChatOpenAI:
    """Create a ChatOpenAI instance configured via environment variables."""
    return ChatOpenAI(
        model=model or os.getenv("SUMMARIZER_MODEL") or os.getenv("TEXT_MODEL", "gpt-4o-mini"),
        base_url=os.getenv("OPENAI_BASE_URL"),
        api_key=os.getenv("OPENAI_API_KEY"),
        temperature=0.2,
        max_tokens=max_tokens,
    )


def answer_question(
    retriever: HybridRetriever,
    question: str,
    memory: Optional[ConversationMemory] = None,
    model: Optional[str] = None,
    # Legacy support: accept flat history list and auto-convert
    history: Optional[List[Dict[str, str]]] = None,
) -> Tuple[str, List[Dict[str, Any]], Dict]:
    """
    Answer a question using hybrid memory + RAG retrieval.

    Args:
        retriever: HybridRetriever instance for the processed tender.
        question:  The user's question.
        memory:    ConversationMemory instance (preferred).
        model:     LLM model override.
        history:   Legacy flat history list (auto-converted to memory).

    Returns:
        (answer_text, retrieved_chunks, updated_memory_dict)
    """
    # ── Initialize or restore memory ─────────────────────────
    if memory is None:
        if history:
            # Legacy path: convert flat history to memory
            memory = ConversationMemory()
            for turn in history:
                memory.add_turn(turn.get("role", "user"), turn.get("content", ""))
        else:
            memory = ConversationMemory()

    # ── Classify intent ──────────────────────────────────────
    intent = classify_intent(question)
    logger.info("Chat intent: %s for question: %.80s...", intent, question)

    # ── Retrieve context (skip for general questions) ────────
    retrieved: List[Dict[str, Any]] = []
    retrieval_context = ""

    if intent in ("tender_query", "follow_up"):
        try:
            retrieved = retriever.retrieve(
                query=question,
                n_results=10,
                expand_parents=True,
                mode="hybrid",
            )
            retrieval_context = _build_retrieval_context(retrieved)
        except Exception as e:
            logger.warning("Retrieval failed: %s", e)
            retrieval_context = ""

    # ── Build conversation context from memory ───────────────
    conversation_context = memory.build_context_block()

    # ── Assemble LLM messages ────────────────────────────────
    if intent == "general" and not retrieval_context:
        system_prompt = _GENERAL_SYSTEM_PROMPT
        user_content = (
            f"Conversation context:\n{conversation_context}\n\n"
            f"User question: {question}\n\n"
            f"Provide a helpful answer."
        )
    else:
        system_prompt = _TENDER_SYSTEM_PROMPT
        user_content_parts = [f"Conversation context:\n{conversation_context}"]
        if retrieval_context:
            user_content_parts.append(
                f"Retrieved Tender Context:\n{retrieval_context}"
            )
        user_content_parts.append(
            f"User question: {question}\n\n"
            f"Provide a detailed, accurate answer with citations."
        )
        user_content = "\n\n".join(user_content_parts)

    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_content),
    ]

    # ── Call LLM ─────────────────────────────────────────────
    llm = _get_llm(model=model)
    response = llm.invoke(messages)
    answer = str(response.content)

    # ── Update memory ────────────────────────────────────────
    memory.add_turn("user", question)
    memory.add_turn("assistant", answer)
    memory.maybe_compress(model=model)

    return answer, retrieved, memory.to_dict()
