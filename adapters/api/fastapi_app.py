"""
Primary / driving adapter: FastAPI.
Knows nothing about LLMs or vector DBs — only calls QueryHandlerPort.
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from domain.ports import QueryHandlerPort
from domain.models import QueryResult


# ── Pydantic schemas (API contract) ──────────────────────────────────────────

class QueryRequest(BaseModel):
    query: str


class PartialAnswerResponse(BaseModel):
    book_id: int
    book_title: str
    short: str
    answer: str
    citations: list[str]


class QueryResponse(BaseModel):
    query: str
    answer: str
    books_consulted: list[int]
    citations: list[str]
    partial_answers: list[PartialAnswerResponse]


# ── App factory ───────────────────────────────────────────────────────────────

def create_app(query_handler: QueryHandlerPort) -> FastAPI:
    app = FastAPI(
        title="HORROCRUXES",
        description="Multi-agent system for answering Harry Potter queries using LangGraph + RAG",
        version="1.0.0",
    )

    @app.get("/health")
    def health():
        return {"status": "ok", "service": "horrocruxes"}

    @app.post("/query", response_model=QueryResponse)
    def handle_query(request: QueryRequest):
        if not request.query.strip():
            raise HTTPException(status_code=400, detail="Query cannot be empty.")

        result: QueryResult = query_handler.handle(request.query)

        if result.error:
            raise HTTPException(status_code=500, detail=result.error)

        return QueryResponse(
            query=result.query,
            answer=result.final_answer,
            books_consulted=result.books_consulted,
            citations=result.citations,
            partial_answers=[
                PartialAnswerResponse(
                    book_id=r.book_id,
                    book_title=r.book_title,
                    short=r.short,
                    answer=r.answer,
                    citations=r.citations,
                )
                for r in result.partial_answers
            ],
        )

    return app
