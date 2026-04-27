from domain.registry import BOOKS
from adapters.llm.gemini_llm import GeminiLLMAdapter
from adapters.rag.pinecone_rag import PineconeRAGAdapter
from adapters.context.file_context import FileContextAdapter
from application.agents.graph import build_graph
from application.query_use_case import QueryUseCase


def create_query_handler() -> QueryUseCase:
    llm = GeminiLLMAdapter()
    rag = PineconeRAGAdapter()
    context_store = FileContextAdapter()
    graph = build_graph(llm=llm, rag=rag, context_store=context_store, books=BOOKS)
    return QueryUseCase(graph=graph)
