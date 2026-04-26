"""
Composition root — the only place that wires concrete adapters to ports.
Everything else depends on abstractions (ports), never on this file.
"""
import os
import uvicorn
from dotenv import load_dotenv

load_dotenv()

from adapters.llm.gemini_llm import GeminiLLMAdapter
from adapters.rag.pinecone_rag import PineconeRAGAdapter
from adapters.context.file_context import FileContextAdapter
from adapters.api.fastapi_app import create_app
from application.query_use_case import QueryUseCase

# ── Dependency injection ──────────────────────────────────────────────────────

llm = GeminiLLMAdapter()
rag = PineconeRAGAdapter()
context_store = FileContextAdapter()

query_handler = QueryUseCase(llm=llm, rag=rag, context_store=context_store)

# ── FastAPI app (also imported by lambda_handler.py) ─────────────────────────

app = create_app(query_handler)

# ── Local dev entry-point ─────────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
