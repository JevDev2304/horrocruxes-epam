from langfuse import observe

from src.domain.models import QueryResult
from src.domain.ports import QueryHandlerPort
from src.application.agents.graph import GraphPort


class QueryUseCase(QueryHandlerPort):
    """
    Primary application service — the only entry point into the domain.
    Driving adapters (FastAPI, Lambda, CLI) call this; it never calls them back.
    """

    def __init__(self, graph: GraphPort) -> None:
        self._graph = graph

    @observe(name="horrocruxes-query")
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

        final_state = self._graph.run(initial_state)

        return QueryResult(
            query=query,
            final_answer=final_state["final_answer"],
            books_consulted=final_state["relevant_book_ids"],
            citations=final_state["citations"],
            partial_answers=final_state["book_responses"],
        )
