"""
Ports (interfaces) — the domain defines WHAT it needs, never HOW.
Adapters in /adapters/ implement these contracts.
"""
from abc import ABC, abstractmethod
from typing import Any

from .models import BookContext, BookAgentOutput, QueryResult, RetrievedChunk


# ── Driven / secondary ports ─────────────────────────────────────────────────

class LLMPort(ABC):
    """Thin wrapper around any chat-completion backend."""

    @abstractmethod
    def chat(
        self,
        system: str,
        user: str,
        model: str | None = None,
        temperature: float = 0.0,
    ) -> str: ...


class VectorStorePort(ABC):
    """Similarity search scoped to a single book via metadata filter."""

    @abstractmethod
    def search(
        self,
        query: str,
        book_id: int,
        top_k: int = 6,
    ) -> list[RetrievedChunk]: ...

    @abstractmethod
    def keyword_search(
        self,
        keywords: list[str],
        book_id: int,
        required_keyword: str = "",
    ) -> list[RetrievedChunk]:
        """Return chunks containing required_keyword AND at least one of keywords."""
        ...

    @abstractmethod
    def add_documents(
        self,
        documents: list[dict[str, Any]],
    ) -> None:
        """documents: list of {content, metadata: {book_id, book_title, chapter, ...}}"""
        ...


class BookLoaderPort(ABC):
    """Loads raw PDF bytes for a given book — source agnostic (S3, local, GCS…)."""

    @abstractmethod
    def load(self, book_id: int) -> bytes: ...


class ContextStorePort(ABC):
    """Returns lightweight per-book context used for routing."""

    @abstractmethod
    def load_all(self) -> list[BookContext]: ...

    @abstractmethod
    def load_book(self, book_id: int) -> BookContext: ...


# ── Driving / primary port ────────────────────────────────────────────────────

class QueryHandlerPort(ABC):
    """The single entry-point exposed to all driving adapters (HTTP, Lambda, CLI)."""

    @abstractmethod
    def handle(self, query: str) -> QueryResult: ...
