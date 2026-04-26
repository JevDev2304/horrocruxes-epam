from dataclasses import dataclass, field
from typing import Optional


@dataclass
class BookContext:
    """Lightweight book context loaded from txt files for routing decisions."""
    book_id: int
    title: str
    short: str
    characters_and_places: str
    summary: str


@dataclass
class RetrievedChunk:
    book_id: int
    book_title: str
    chapter: str
    content: str
    score: float


@dataclass
class BookAgentInput:
    book_id: int
    book_title: str
    query: str


@dataclass
class BookAgentOutput:
    book_id: int
    book_title: str
    short: str
    answer: str
    citations: list[str] = field(default_factory=list)
    chunks_used: list[RetrievedChunk] = field(default_factory=list)


@dataclass
class ExhaustiveListOutput:
    book_id: int
    book_title: str
    short: str
    items: list[str] = field(default_factory=list)


@dataclass
class QueryResult:
    query: str
    final_answer: str
    books_consulted: list[int]
    citations: list[str] = field(default_factory=list)
    partial_answers: list[BookAgentOutput] = field(default_factory=list)
    error: Optional[str] = None
