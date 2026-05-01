"""
Smoke tests using stub implementations of the ports — no real LLM or vector DB needed.
"""
import os
import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("API_KEY", "test-key")

from src.domain.models import BookContext, RetrievedChunk
from src.domain.ports import LLMPort, VectorStorePort, ContextStorePort
from src.adapters.api.fastapi_app import create_app


# ── Stubs ─────────────────────────────────────────────────────────────────────

class StubLLM(LLMPort):
    def chat(self, system, user, model=None, temperature=0.0) -> str:
        if "Return JSON" in user:
            return '{"book_ids": [1], "rag_queries": ["stub query"], "exhaustive": false, "required_keyword": ""}'
        return f"Stub answer for: {user[:60]}"


class StubRAG(VectorStorePort):
    def search(self, query, book_id, top_k=6) -> list[RetrievedChunk]:
        return [
            RetrievedChunk(
                book_id=book_id,
                book_title=f"Book {book_id}",
                chapter="Chapter 1",
                content=f"Stub passage about '{query}' from book {book_id}.",
                score=0.9,
            )
        ]

    def keyword_search(self, keywords, book_id, required_keyword="") -> list[RetrievedChunk]:
        return [
            RetrievedChunk(
                book_id=book_id,
                book_title=f"Book {book_id}",
                chapter="Chapter 1",
                content=f"Stub keyword passage from book {book_id}.",
                score=0.9,
            )
        ]

    def add_documents(self, documents) -> None:
        pass


class StubContextStore(ContextStorePort):
    def load_all(self) -> list[BookContext]:
        return [
            BookContext(
                book_id=i,
                title=f"Book {i}",
                short=f"B{i}",
                characters_and_places="Harry, Ron, Hermione, Hogwarts",
                summary=f"Summary of book {i}.",
            )
            for i in range(1, 8)
        ]

    def load_book(self, book_id) -> BookContext:
        return self.load_all()[book_id - 1]


class StubGraph:
    def run(self, initial_state: dict) -> dict:
        return {
            "final_answer": f"Stub answer for: {initial_state['query']}",
            "relevant_book_ids": [1],
            "citations": [],
            "book_responses": [],
        }


# ── Tests ─────────────────────────────────────────────────────────────────────

_AUTH = {"X-API-Key": "test-key"}


@pytest.fixture
def client():
    from src.application.query_use_case import QueryUseCase
    handler = QueryUseCase(graph=StubGraph())
    app = create_app(handler)
    return TestClient(app)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_unauthorized_rejected(client):
    r = client.post("/query", json={"query": "Who is Harry Potter?"})
    assert r.status_code == 401


def test_query_returns_answer(client):
    r = client.post("/query", json={"query": "Who is Harry Potter?"}, headers=_AUTH)
    assert r.status_code == 200
    data = r.json()
    assert "answer" in data
    assert len(data["answer"]) > 0
    assert "books_consulted" in data


def test_empty_query_rejected(client):
    r = client.post("/query", json={"query": "   "}, headers=_AUTH)
    assert r.status_code == 400
