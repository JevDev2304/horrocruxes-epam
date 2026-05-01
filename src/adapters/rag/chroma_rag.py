from typing import Any

import chromadb
from chromadb.utils.embedding_functions import GoogleGenerativeAiEmbeddingFunction

from src.domain.models import RetrievedChunk
from src.domain.ports import VectorStorePort
from src.config import CHROMA_DIR, COLLECTION_NAME, TOP_K


class ChromaRAGAdapter(VectorStorePort):
    """Secondary adapter: ChromaDB + Google embeddings, filtered by book_id metadata."""

    def __init__(self, embedding_model: str = "models/text-embedding-004") -> None:
        self._client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        self._embed_fn = GoogleGenerativeAiEmbeddingFunction(
            model_name=embedding_model,
        )
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION_NAME,
            embedding_function=self._embed_fn,
            metadata={"hnsw:space": "cosine"},
        )

    # ── VectorStorePort ───────────────────────────────────────────────────────

    def search(
        self,
        query: str,
        book_id: int,
        top_k: int = TOP_K,
    ) -> list[RetrievedChunk]:
        results = self._collection.query(
            query_texts=[query],
            n_results=top_k,
            where={"book_id": {"$eq": book_id}},
            include=["documents", "metadatas", "distances"],
        )
        chunks: list[RetrievedChunk] = []
        for doc, meta, dist in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):
            chunks.append(
                RetrievedChunk(
                    book_id=meta.get("book_id", book_id),
                    book_title=meta.get("book_title", ""),
                    chapter=meta.get("chapter", ""),
                    content=doc,
                    score=1.0 - dist,  # cosine distance → similarity
                )
            )
        return chunks

    def keyword_search(
        self,
        keywords: list[str],
        book_id: int,
        required_keyword: str = "",
    ) -> list[RetrievedChunk]:
        chunks: list[RetrievedChunk] = []
        seen: set[str] = set()
        req_lower = required_keyword.lower()
        kw_lower = [k.lower() for k in keywords]

        for keyword in keywords:
            results = self._collection.get(
                where={"book_id": {"$eq": book_id}},
                where_document={"$contains": keyword},
                include=["documents", "metadatas"],
            )
            for doc, meta in zip(results["documents"], results["metadatas"]):
                doc_lower = doc.lower()
                if req_lower and req_lower not in doc_lower:
                    continue
                if kw_lower and not any(k in doc_lower for k in kw_lower):
                    continue
                key = doc[:80]
                if key not in seen:
                    seen.add(key)
                    chunks.append(
                        RetrievedChunk(
                            book_id=meta.get("book_id", book_id),
                            book_title=meta.get("book_title", ""),
                            chapter=meta.get("chapter", ""),
                            content=doc,
                            score=1.0,
                        )
                    )
        return chunks

    def add_documents(self, documents: list[dict[str, Any]]) -> None:
        """
        documents: list of {
            "id": str,
            "content": str,
            "metadata": {"book_id": int, "book_title": str, "chapter": str, ...}
        }
        """
        self._collection.upsert(
            ids=[d["id"] for d in documents],
            documents=[d["content"] for d in documents],
            metadatas=[d["metadata"] for d in documents],
        )
