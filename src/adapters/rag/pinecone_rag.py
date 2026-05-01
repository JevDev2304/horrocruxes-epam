import logging
import os
import time
from typing import Any

from pinecone import Pinecone
from pinecone.exceptions import PineconeApiException

from src.domain.models import RetrievedChunk
from src.domain.ports import VectorStorePort
from src.config import PINECONE_INDEX, PINECONE_NAMESPACE, TOP_K

_logger = logging.getLogger(__name__)


def _upsert_with_retry(index, namespace: str, records: list, max_attempts: int = 5) -> None:
    for attempt in range(max_attempts):
        try:
            index.upsert_records(namespace, records)
            return
        except PineconeApiException as e:
            if e.status == 429 and attempt < max_attempts - 1:
                wait = 15 * (attempt + 1)
                _logger.warning(
                    "Pinecone rate limit — retrying in %ds (attempt %d/%d)",
                    wait, attempt + 1, max_attempts,
                )
                time.sleep(wait)
            else:
                raise


class PineconeRAGAdapter(VectorStorePort):
    """
    Secondary adapter: Pinecone with integrated embedding (llama-text-embed-v2).
    Pinecone handles embeddings — no external embedding API needed.
    Uses the Records API for upsert and the Search API for retrieval.
    """

    def __init__(self) -> None:
        pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
        self._index = pc.Index(PINECONE_INDEX)
        self._namespace = PINECONE_NAMESPACE

    # ── VectorStorePort ───────────────────────────────────────────────────────

    def search(
        self,
        query: str,
        book_id: int,
        top_k: int = TOP_K,
    ) -> list[RetrievedChunk]:
        results = self._index.search(
            namespace=self._namespace,
            query={
                "inputs": {"text": query},
                "top_k": top_k,
                "filter": {"book_id": {"$eq": book_id}},
            },
            fields=["text", "book_id", "book_title", "chapter"],
        )
        chunks = []
        for hit in results.get("result", {}).get("hits", []):
            fields = hit.get("fields", {})
            chunks.append(
                RetrievedChunk(
                    book_id=fields.get("book_id", book_id),
                    book_title=fields.get("book_title", ""),
                    chapter=fields.get("chapter", ""),
                    content=fields.get("text", ""),
                    score=hit.get("_score", 0.0),
                )
            )
        return chunks

    def keyword_search(
        self,
        keywords: list[str],
        book_id: int,
        required_keyword: str = "",
    ) -> list[RetrievedChunk]:
        """Per-keyword semantic search with AND filter in memory.

        A chunk is kept only if it contains required_keyword AND at least one of keywords.
        """
        req_lower = required_keyword.lower()
        lower_keywords = [kw.lower() for kw in keywords]
        seen: set[str] = set()
        chunks: list[RetrievedChunk] = []

        for keyword in keywords:
            results = self._index.search(
                namespace=self._namespace,
                query={
                    "inputs": {"text": keyword},
                    "top_k": 500,
                    "filter": {"book_id": {"$eq": book_id}},
                },
                fields=["text", "book_id", "book_title", "chapter"],
            )
            for hit in results.get("result", {}).get("hits", []):
                fields = hit.get("fields", {})
                text: str = fields.get("text", "")
                text_lower = text.lower()
                if req_lower and req_lower not in text_lower:
                    continue
                if lower_keywords and not any(kw in text_lower for kw in lower_keywords):
                    continue
                key = text[:80]
                if key in seen:
                    continue
                seen.add(key)
                chunks.append(
                    RetrievedChunk(
                        book_id=fields.get("book_id", book_id),
                        book_title=fields.get("book_title", ""),
                        chapter=fields.get("chapter", ""),
                        content=text,
                        score=hit.get("_score", 1.0),
                    )
                )
        return chunks

    def add_documents(self, documents: list[dict[str, Any]]) -> None:
        """
        documents: list of {
            "id": str,
            "content": str,
            "metadata": {"book_id": int, "book_title": str, "chapter": str}
        }
        Uses Pinecone's Records API — chunk_text is the field Pinecone embeds automatically.
        """
        records = [
            {
                "_id": doc["id"],
                "text": doc["content"],
                **doc["metadata"],
            }
            for doc in documents
        ]
        _upsert_with_retry(self._index, self._namespace, records)
