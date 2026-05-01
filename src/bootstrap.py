from src.domain.registry import BOOKS
from src.adapters.llm.gemini_llm import GeminiLLMAdapter
from src.adapters.rag.pinecone_rag import PineconeRAGAdapter
from src.adapters.context.file_context import FileContextAdapter
from src.application.agents.graph import build_graph
from src.application.query_use_case import QueryUseCase


def create_query_handler() -> QueryUseCase:
    llm = GeminiLLMAdapter()
    rag = PineconeRAGAdapter()
    context_store = FileContextAdapter()
    graph = build_graph(llm=llm, rag=rag, context_store=context_store, books=BOOKS)
    return QueryUseCase(graph=graph)
