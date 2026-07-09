"""
Qdrant vector store for the Tender Intelligence Pipeline.

Handles:
  - Creating and managing a persistent local Qdrant collection
  - Generating dense + sparse embeddings via fastembed (fully local, no API)
  - Upserting chunks with metadata (batched for efficiency)
  - Semantic search, keyword search, and hybrid search
  - Parent-child chunk retrieval (micro → section)

Uses Qdrant's local mode (no external server required).
Embeddings:
  Dense  → BAAI/bge-small-en-v1.5  (384 dims, excellent quality/speed)
  Sparse → Qdrant/bm25             (exact keyword matching)
"""

import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .models import Chunk

logger = logging.getLogger(__name__)

# ── Configuration ────────────────────────────────────────────
_BATCH_SIZE = 16

# fastembed model identifiers (downloaded locally on first use)
_DENSE_MODEL = "BAAI/bge-small-en-v1.5"
_SPARSE_MODEL = "Qdrant/bm25"

# Qdrant vector field names
_DENSE_VECTOR_NAME = "dense"
_SPARSE_VECTOR_NAME = "sparse"


class VectorStore:
    """
    Persistent Qdrant vector store with hybrid (dense + sparse) embeddings.

    All embedding generation and search happens locally — no external API
    calls are made.  Qdrant runs in-process via its local mode.

    Usage:
        store = VectorStore(persist_dir="output/tender/vector_db")
        count = store.index_chunks(chunks)
        results = store.search("eligibility criteria", n_results=5)
    """

    def __init__(
        self,
        persist_dir: str,
        collection_name: str = "tender_chunks",
    ):
        """
        Open or create a persistent local Qdrant collection with dense
        and sparse vector support.

        Args:
            persist_dir:     Directory to persist the Qdrant database.
            collection_name: Name of the collection.
        """
        from qdrant_client import QdrantClient, models

        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.collection_name = collection_name

        # ── Initialise Qdrant local client ───────────────────
        self.client = QdrantClient(path=str(self.persist_dir))

        # ── Initialise fastembed encoders ────────────────────
        from fastembed import TextEmbedding, SparseTextEmbedding

        logger.info(f"Loading dense model: {_DENSE_MODEL}")
        self._dense_encoder = TextEmbedding(model_name=_DENSE_MODEL)

        logger.info(f"Loading sparse model: {_SPARSE_MODEL}")
        self._sparse_encoder = SparseTextEmbedding(model_name=_SPARSE_MODEL)

        # Detect dense vector dimensionality from a probe embedding
        probe = list(self._dense_encoder.embed(["probe"]))[0]
        self._dense_dim = len(probe)
        logger.info(f"Dense dimension: {self._dense_dim}")

        # ── Create collection if it doesn't exist ────────────
        existing = [c.name for c in self.client.get_collections().collections]
        if collection_name not in existing:
            self.client.create_collection(
                collection_name=collection_name,
                vectors_config={
                    _DENSE_VECTOR_NAME: models.VectorParams(
                        size=self._dense_dim,
                        distance=models.Distance.COSINE,
                    ),
                },
                sparse_vectors_config={
                    _SPARSE_VECTOR_NAME: models.SparseVectorParams(
                        index=models.SparseIndexParams(on_disk=False),
                    ),
                },
            )
            logger.info(
                f"Created Qdrant collection '{collection_name}' "
                f"at {persist_dir}"
            )
        else:
            logger.info(
                f"Opened existing Qdrant collection '{collection_name}' "
                f"at {persist_dir} "
                f"(docs: {self.client.count(collection_name).count})"
            )

        # ── Clause reference index (lightweight lookup) ──────
        # Maps normalised clause strings → list of chunk IDs
        self._clause_index: Dict[str, List[str]] = {}

    # ══════════════════════════════════════════════════════════
    #  Indexing
    # ══════════════════════════════════════════════════════════

    def index_chunks(self, chunks: List[Chunk]) -> int:
        """
        Embed and upsert all chunks into the Qdrant collection.

        Dense and sparse embeddings are generated locally via fastembed.

        Args:
            chunks: List of Chunk objects produced by SemanticChunker.

        Returns:
            Number of chunks successfully indexed.
        """
        from qdrant_client import models

        if not chunks:
            logger.warning("No chunks to index.")
            return 0

        total_indexed = 0

        for batch_start in range(0, len(chunks), _BATCH_SIZE):
            batch = chunks[batch_start : batch_start + _BATCH_SIZE]
            texts = [c.content for c in batch]

            try:
                # Generate embeddings locally
                dense_vecs = list(self._dense_encoder.embed(texts))
                sparse_vecs = list(self._sparse_encoder.embed(texts))

                points = []
                for i, chunk in enumerate(batch):
                    # Build the clause index on-the-fly
                    self._index_clauses(chunk)

                    sv = sparse_vecs[i]
                    point = models.PointStruct(
                        id=batch_start + i,  # numeric ID
                        vector={
                            _DENSE_VECTOR_NAME: dense_vecs[i].tolist(),
                            _SPARSE_VECTOR_NAME: models.SparseVector(
                                indices=sv.indices.tolist(),
                                values=sv.values.tolist(),
                            ),
                        },
                        payload={
                            "chunk_id": chunk.id,
                            "content": chunk.content,
                            **self._sanitize_metadata(chunk.metadata),
                        },
                    )
                    points.append(point)

                self.client.upsert(
                    collection_name=self.collection_name,
                    points=points,
                )
                total_indexed += len(batch)
                logger.debug(
                    f"Indexed batch {batch_start // _BATCH_SIZE + 1}: "
                    f"{len(batch)} chunks"
                )

            except Exception as e:
                logger.error(f"Failed to index batch: {e}", exc_info=True)

        logger.info(
            f"Indexed {total_indexed}/{len(chunks)} chunks into Qdrant"
        )
        return total_indexed

    # ══════════════════════════════════════════════════════════
    #  Search — Dense, Sparse, and Hybrid
    # ══════════════════════════════════════════════════════════

    def search(
        self,
        query: str,
        n_results: int = 10,
        chunk_type: Optional[str] = None,
        mode: str = "hybrid",
    ) -> List[Dict[str, Any]]:
        """
        Search for chunks relevant to *query*.

        Args:
            query:      Natural language query.
            n_results:  Maximum results to return.
            chunk_type: Optional filter ("micro", "table", "figure", "section").
            mode:       "dense", "sparse", or "hybrid" (default).

        Returns:
            List of result dicts: {id, content, metadata, score}.
        """
        if mode == "dense":
            return self._dense_search(query, n_results, chunk_type)
        elif mode == "sparse":
            return self._sparse_search(query, n_results, chunk_type)
        else:
            return self._hybrid_search(query, n_results, chunk_type)

    def _dense_search(
        self,
        query: str,
        n_results: int,
        chunk_type: Optional[str],
    ) -> List[Dict[str, Any]]:
        """Semantic similarity search using dense embeddings."""
        from qdrant_client import models

        query_vec = list(self._dense_encoder.embed([query]))[0].tolist()
        query_filter = self._build_filter(chunk_type)

        res = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vec,
            using=_DENSE_VECTOR_NAME,
            query_filter=query_filter,
            limit=n_results,
            with_payload=True,
        )
        results = res.points
        return self._format_results(results)

    def _sparse_search(
        self,
        query: str,
        n_results: int,
        chunk_type: Optional[str],
    ) -> List[Dict[str, Any]]:
        """Exact keyword search using sparse (BM25) embeddings."""
        from qdrant_client import models

        sparse_emb = list(self._sparse_encoder.embed([query]))[0]
        query_filter = self._build_filter(chunk_type)

        res = self.client.query_points(
            collection_name=self.collection_name,
            query=models.SparseVector(
                indices=list(sparse_emb.indices),
                values=list(sparse_emb.values),
            ),
            using=_SPARSE_VECTOR_NAME,
            query_filter=query_filter,
            limit=n_results,
            with_payload=True,
        )
        results = res.points
        return self._format_results(results)

    def _hybrid_search(
        self,
        query: str,
        n_results: int,
        chunk_type: Optional[str],
    ) -> List[Dict[str, Any]]:
        """
        Hybrid search: run dense + sparse in parallel, fuse with
        Reciprocal Rank Fusion (RRF).

        This is the recommended search mode for tender documents where
        both semantic meaning AND exact keywords matter.
        """
        # Fetch more candidates from each channel to give RRF enough signal
        fetch_k = min(n_results * 3, 50)

        dense_results = self._dense_search(query, fetch_k, chunk_type)
        sparse_results = self._sparse_search(query, fetch_k, chunk_type)

        fused = self._reciprocal_rank_fusion(
            dense_results, sparse_results, k=60
        )
        return fused[:n_results]

    # ── Reciprocal Rank Fusion (RRF) ─────────────────────────

    @staticmethod
    def _reciprocal_rank_fusion(
        *result_lists: List[Dict[str, Any]],
        k: int = 60,
    ) -> List[Dict[str, Any]]:
        """
        Merge multiple ranked result lists using RRF.

        RRF score for document d = Σ  1 / (k + rank_i(d))
        where rank_i is the position in result list i (1-based).

        Args:
            *result_lists: Variable number of result lists to fuse.
            k: RRF constant (default 60, standard value from the paper).

        Returns:
            Merged and re-scored list, sorted by descending RRF score.
        """
        rrf_scores: Dict[str, float] = {}
        doc_map: Dict[str, Dict[str, Any]] = {}

        for results in result_lists:
            for rank, result in enumerate(results, start=1):
                doc_id = result["id"]
                rrf_scores[doc_id] = rrf_scores.get(doc_id, 0.0) + 1.0 / (
                    k + rank
                )
                doc_map[doc_id] = result

        # Sort by descending RRF score
        sorted_ids = sorted(rrf_scores, key=rrf_scores.get, reverse=True)

        output = []
        for doc_id in sorted_ids:
            entry = dict(doc_map[doc_id])
            entry["score"] = rrf_scores[doc_id]
            output.append(entry)

        return output

    # ══════════════════════════════════════════════════════════
    #  Clause Reference Index
    # ══════════════════════════════════════════════════════════

    _CLAUSE_PATTERN = re.compile(
        r"""
        (?:clause|section|article|annexure|appendix|schedule)  # keyword
        \s*                                                     # optional space
        [\-:]?\s*                                               # optional separator
        (\d+(?:\.\d+)*)                                         # numbering: 4.2.1
        """,
        re.IGNORECASE | re.VERBOSE,
    )

    def _index_clauses(self, chunk: Chunk) -> None:
        """Extract clause references from a chunk and add to the index."""
        text = chunk.content
        for match in self._CLAUSE_PATTERN.finditer(text):
            clause_num = match.group(1)             # e.g. "4.2.1"
            key_full = match.group(0).strip().lower()  # e.g. "clause 4.2.1"
            # Index under both the full key and just the number
            for key in (key_full, clause_num):
                normalised = key.strip().lower()
                self._clause_index.setdefault(normalised, [])
                if chunk.id not in self._clause_index[normalised]:
                    self._clause_index[normalised].append(chunk.id)

    def lookup_clause(self, clause_ref: str) -> List[Dict[str, Any]]:
        """
        Direct lookup of a clause reference — bypasses vector search.

        Args:
            clause_ref: e.g. "Clause 4.2", "4.2.1", "Annexure B"

        Returns:
            List of matching chunks (dicts with id, content, metadata).
        """
        normalised = clause_ref.strip().lower()

        # Try exact match first, then partial
        chunk_ids = self._clause_index.get(normalised, [])

        if not chunk_ids:
            # Partial match: look for keys containing the query
            for key, ids in self._clause_index.items():
                if normalised in key or key in normalised:
                    chunk_ids.extend(ids)

        if not chunk_ids:
            return []

        # Fetch the actual chunk payloads from Qdrant
        results = []
        try:
            from qdrant_client import models

            scroll_result = self.client.scroll(
                collection_name=self.collection_name,
                scroll_filter=models.Filter(
                    should=[
                        models.FieldCondition(
                            key="chunk_id",
                            match=models.MatchValue(value=cid),
                        )
                        for cid in set(chunk_ids)
                    ]
                ),
                limit=len(set(chunk_ids)),
                with_payload=True,
            )
            for point in scroll_result[0]:
                payload = point.payload or {}
                results.append(
                    {
                        "id": payload.get("chunk_id", str(point.id)),
                        "content": payload.get("content", ""),
                        "metadata": {
                            k: v
                            for k, v in payload.items()
                            if k not in ("chunk_id", "content")
                        },
                        "score": 1.0,  # direct match
                    }
                )
        except Exception as e:
            logger.error(f"Clause lookup failed: {e}")

        return results

    # ══════════════════════════════════════════════════════════
    #  Parent-Child Retrieval
    # ══════════════════════════════════════════════════════════

    def get_parent_section(
        self, chunk_result: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Given a micro/table/figure chunk result, fetch its parent
        section chunk for expanded context.

        Uses the 'section_id' from metadata to find the corresponding
        section-level chunk (whose chunk_id is "section_{section_id}").

        Returns:
            The parent section chunk as a dict, or None if not found.
        """
        section_id = chunk_result.get("metadata", {}).get("section_id", "")
        if not section_id:
            return None

        parent_chunk_id = f"section_{section_id}"
        try:
            from qdrant_client import models

            scroll_result = self.client.scroll(
                collection_name=self.collection_name,
                scroll_filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="chunk_id",
                            match=models.MatchValue(value=parent_chunk_id),
                        )
                    ]
                ),
                limit=1,
                with_payload=True,
            )
            points = scroll_result[0]
            if points:
                payload = points[0].payload or {}
                return {
                    "id": payload.get("chunk_id", str(points[0].id)),
                    "content": payload.get("content", ""),
                    "metadata": {
                        k: v
                        for k, v in payload.items()
                        if k not in ("chunk_id", "content")
                    },
                }
        except Exception as e:
            logger.debug(f"Could not fetch parent section: {e}")

        return None

    # ══════════════════════════════════════════════════════════
    #  Stats
    # ══════════════════════════════════════════════════════════

    def get_stats(self) -> Dict[str, Any]:
        """Get collection statistics."""
        from qdrant_client import models

        total = self.client.count(self.collection_name).count

        type_counts = {}
        for ctype in ("micro", "table", "figure", "section"):
            try:
                result = self.client.count(
                    self.collection_name,
                    count_filter=models.Filter(
                        must=[
                            models.FieldCondition(
                                key="chunk_type",
                                match=models.MatchValue(value=ctype),
                            )
                        ]
                    ),
                )
                type_counts[ctype] = result.count
            except Exception:
                type_counts[ctype] = 0

        return {
            "total_chunks": total,
            "chunks_by_type": type_counts,
            "clause_index_entries": len(self._clause_index),
            "persist_dir": str(self.persist_dir),
        }

    # ══════════════════════════════════════════════════════════
    #  Helpers
    # ══════════════════════════════════════════════════════════

    def _build_filter(self, chunk_type: Optional[str]):
        """Build a Qdrant Filter for optional chunk_type filtering."""
        if not chunk_type:
            return None

        from qdrant_client import models

        return models.Filter(
            must=[
                models.FieldCondition(
                    key="chunk_type",
                    match=models.MatchValue(value=chunk_type),
                )
            ]
        )

    @staticmethod
    def _format_results(
        scored_points,
    ) -> List[Dict[str, Any]]:
        """Convert Qdrant ScoredPoint results into clean dicts."""
        output: List[Dict[str, Any]] = []
        for sp in scored_points:
            payload = sp.payload or {}
            output.append(
                {
                    "id": payload.get("chunk_id", str(sp.id)),
                    "content": payload.get("content", ""),
                    "metadata": {
                        k: v
                        for k, v in payload.items()
                        if k not in ("chunk_id", "content")
                    },
                    "score": sp.score,
                }
            )
        return output

    @staticmethod
    def _sanitize_metadata(meta: Dict[str, Any]) -> Dict[str, Any]:
        """
        Ensure all metadata values are Qdrant-compatible types.

        Qdrant payloads accept: str, int, float, bool, list, dict.
        Convert None to empty string.
        """
        sanitized = {}
        for key, value in meta.items():
            if value is None:
                sanitized[key] = ""
            elif isinstance(value, (str, int, float, bool, list, dict)):
                sanitized[key] = value
            else:
                sanitized[key] = str(value)
        return sanitized
