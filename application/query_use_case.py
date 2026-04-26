from domain.models import QueryResult
from domain.ports import LLMPort, VectorStorePort, ContextStorePort, QueryHandlerPort
from agents.graph import build_graph


class QueryUseCase(QueryHandlerPort):
    """
    Primary application service — the only entry point into the domain.
    Driving adapters (FastAPI, Lambda, CLI) call this; it never calls them back.
    """

    def __init__(
        self,
        llm: LLMPort,
        rag: VectorStorePort,
        context_store: ContextStorePort,
    ) -> None:
        self._graph = build_graph(llm, rag, context_store)

    def handle(self, query: str) -> QueryResult:
        initial_state = {
            "query": query,
            "book_contexts": [],
            "relevant_book_ids": [],
            "rag_queries": [],
            "exhaustive_search": False,
            "required_keyword": "",
            "search_patterns": {},
            "book_responses": [],
            "exhaustive_lists": [],
            "final_answer": "",
            "citations": [],
        }

        final_state = self._graph.invoke(initial_state)

        return QueryResult(
            query=query,
            final_answer=final_state["final_answer"],
            books_consulted=final_state["relevant_book_ids"],
            citations=final_state["citations"],
            partial_answers=final_state["book_responses"],
        )
