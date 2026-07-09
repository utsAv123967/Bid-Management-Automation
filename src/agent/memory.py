"""
Conversation Memory Manager for the Tender Chatbot.

Implements a 3-layer hybrid memory architecture:
  Layer 1 — Sliding Window:  Last N turns kept verbatim
  Layer 2 — Running Summary: Compressed older turns
  Layer 3 — RAG Retrieval:   Handled externally by HybridRetriever

The memory is serializable to/from dict so it can be transported
across API boundaries (Python backend ↔ Next.js frontend).
"""

import logging
import os
from typing import Any, Dict, List, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

logger = logging.getLogger(__name__)

# ── Configuration ────────────────────────────────────────────
WINDOW_SIZE = 6          # Keep last 6 turns verbatim (3 user + 3 assistant)
COMPRESS_BATCH = 2       # Compress 2 turns at a time when window overflows


class ConversationMemory:
    """
    Manages a 3-layer conversation context for the tender chatbot.

    Usage:
        memory = ConversationMemory()
        memory.add_turn("user", "What is the EMD?")
        memory.add_turn("assistant", "The EMD is 5 lakhs [Source: Chunk xyz]")
        prompt_block = memory.build_context_block()
        memory.maybe_compress(llm)   # compress if window is full
    """

    def __init__(
        self,
        running_summary: str = "",
        recent_turns: Optional[List[Dict[str, str]]] = None,
        total_turns: int = 0,
    ):
        self.running_summary = running_summary
        self.recent_turns: List[Dict[str, str]] = recent_turns or []
        self.total_turns = total_turns

    # ── Core operations ──────────────────────────────────────

    def add_turn(self, role: str, content: str) -> None:
        """Add a new turn to the sliding window."""
        self.recent_turns.append({"role": role, "content": content})
        self.total_turns += 1

    def maybe_compress(self, model: Optional[str] = None) -> None:
        """
        If the sliding window exceeds WINDOW_SIZE, compress the oldest
        COMPRESS_BATCH turns into the running summary via an LLM call.

        This is the "rolling summarization" step — it runs only when
        the window overflows, not on every turn.
        """
        if len(self.recent_turns) <= WINDOW_SIZE:
            return

        overflow = len(self.recent_turns) - WINDOW_SIZE
        batch_size = max(COMPRESS_BATCH, overflow)
        turns_to_compress = self.recent_turns[:batch_size]
        self.recent_turns = self.recent_turns[batch_size:]

        turns_text = "\n".join(
            f"{t['role'].title()}: {t['content']}" for t in turns_to_compress
        )

        try:
            llm = ChatOpenAI(
                model=model or os.getenv("SUMMARIZER_MODEL") or os.getenv("TEXT_MODEL", "gpt-4o-mini"),
                base_url=os.getenv("OPENAI_BASE_URL"),
                api_key=os.getenv("OPENAI_API_KEY"),
                temperature=0.0,
                max_tokens=512,
            )

            if self.running_summary:
                prompt = (
                    f"You are a conversation summarizer. Below is an existing summary "
                    f"of earlier conversation turns, followed by new turns that just "
                    f"fell out of the active window. Update the summary to incorporate "
                    f"the new turns. Keep it concise (max 200 words) but preserve all "
                    f"key facts, decisions, and tender-specific details.\n\n"
                    f"EXISTING SUMMARY:\n{self.running_summary}\n\n"
                    f"NEW TURNS TO INCORPORATE:\n{turns_text}\n\n"
                    f"UPDATED SUMMARY:"
                )
            else:
                prompt = (
                    f"You are a conversation summarizer. Summarize the following "
                    f"conversation turns into a concise paragraph (max 150 words). "
                    f"Preserve all key facts, decisions, questions asked, and "
                    f"tender-specific details mentioned.\n\n"
                    f"TURNS:\n{turns_text}\n\n"
                    f"SUMMARY:"
                )

            response = llm.invoke([HumanMessage(content=prompt)])
            self.running_summary = str(response.content).strip()
            logger.info(
                "Compressed %d turns into running summary (%d chars)",
                len(turns_to_compress),
                len(self.running_summary),
            )
        except Exception as e:
            logger.warning(
                "Failed to compress conversation history: %s. "
                "Falling back to simple concatenation.",
                e,
            )
            # Fallback: just append raw text to summary
            fallback = "\n".join(
                f"- {t['role'].title()}: {t['content'][:200]}"
                for t in turns_to_compress
            )
            if self.running_summary:
                self.running_summary += "\n" + fallback
            else:
                self.running_summary = fallback

    def build_context_block(self) -> str:
        """
        Assemble the full conversation context block for the LLM prompt.

        Returns a formatted string containing:
          - Running summary (if any)
          - Recent turns (verbatim)
        """
        parts: List[str] = []

        if self.running_summary:
            parts.append(
                f"## Earlier Conversation Summary\n{self.running_summary}"
            )

        if self.recent_turns:
            recent_text = "\n".join(
                f"{t['role'].title()}: {t['content']}" for t in self.recent_turns
            )
            parts.append(f"## Recent Conversation\n{recent_text}")

        if not parts:
            return "No prior conversation."

        return "\n\n".join(parts)

    def get_display_messages(self) -> List[Dict[str, str]]:
        """
        Return all turns suitable for display in the UI chat window.

        This returns the recent_turns list. The running_summary is
        internal context, not shown as individual chat bubbles.
        """
        return list(self.recent_turns)

    # ── Serialization ────────────────────────────────────────

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to a JSON-safe dictionary for API transport."""
        return {
            "running_summary": self.running_summary,
            "recent_turns": self.recent_turns,
            "total_turns": self.total_turns,
        }

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]] = None) -> "ConversationMemory":
        """Deserialize from a dictionary. Returns empty memory if data is None."""
        if not data:
            return cls()
        return cls(
            running_summary=data.get("running_summary", ""),
            recent_turns=data.get("recent_turns", []),
            total_turns=data.get("total_turns", 0),
        )

    def __repr__(self) -> str:
        return (
            f"ConversationMemory(total_turns={self.total_turns}, "
            f"window={len(self.recent_turns)}, "
            f"summary_len={len(self.running_summary)})"
        )
