"""
LangGraph graph definition for HORROCRUXES.

Normal mode:
  orchestrator → book_agent_1..7 (parallel) → consolidator → END

Exhaustive mode:
  orchestrator → book_agent_1..7 (parallel) ──────────────────┐
              └→ pattern_generator → list_extractor_1..7 (parallel) ┘→ consolidator → END
"""
from typing import Protocol

from langgraph.graph import StateGraph, END
from langgraph.types import Send

from src.domain.ports import LLMPort, VectorStorePort, ContextStorePort
from .state import HorrocruxesState
from .orchestrator_node import make_orchestrator_node
from .book_agent_node import make_book_agent_node
from .pattern_generator_node import make_pattern_generator_node
from .list_extractor_node import make_list_extractor_node
from .consolidator_node import make_consolidator_node

ORCHESTRATOR = "orchestrator"
PATTERN_GENERATOR = "pattern_generator"
CONSOLIDATOR = "consolidator"


class GraphPort(Protocol):
    def run(self, initial_state: dict) -> dict: ...


class _CompiledGraph:
    def __init__(self, graph) -> None:
        self._graph = graph

    def run(self, initial_state: dict) -> dict:
        return self._graph.invoke(initial_state)


def _book_node_name(book_id: int) -> str:
    return f"book_agent_{book_id}"


def _extractor_node_name(book_id: int) -> str:
    return f"list_extractor_{book_id}"


def _orchestrator_fan_out(state: HorrocruxesState) -> list[Send]:
    """Book agents always run. Pattern generator runs only in exhaustive mode."""
    sends = [
        Send(_book_node_name(book_id), state)
        for book_id in state["relevant_book_ids"]
    ]
    if state.get("exhaustive_search"):
        sends.append(Send(PATTERN_GENERATOR, state))
    return sends


def _pattern_generator_fan_out(state: HorrocruxesState) -> list[Send]:
    """After patterns are generated, fan out to list extractors."""
    return [
        Send(_extractor_node_name(book_id), state)
        for book_id in state["relevant_book_ids"]
    ]


def build_graph(
    llm: LLMPort,
    rag: VectorStorePort,
    context_store: ContextStorePort,
    books: dict[int, dict],
) -> GraphPort:
    builder = StateGraph(HorrocruxesState)

    builder.add_node(ORCHESTRATOR, make_orchestrator_node(llm, context_store))
    builder.add_node(PATTERN_GENERATOR, make_pattern_generator_node(llm, books))

    for book_id, book_meta in books.items():
        builder.add_node(_book_node_name(book_id), make_book_agent_node(book_id, book_meta, llm, rag))
        builder.add_node(_extractor_node_name(book_id), make_list_extractor_node(book_id, book_meta, llm, rag))

    builder.add_node(CONSOLIDATOR, make_consolidator_node(llm))

    builder.set_entry_point(ORCHESTRATOR)
    builder.add_conditional_edges(ORCHESTRATOR, _orchestrator_fan_out)
    builder.add_conditional_edges(PATTERN_GENERATOR, _pattern_generator_fan_out)

    for book_id in books:
        builder.add_edge(_book_node_name(book_id), CONSOLIDATOR)
        builder.add_edge(_extractor_node_name(book_id), CONSOLIDATOR)

    builder.add_edge(CONSOLIDATOR, END)

    return _CompiledGraph(builder.compile())
