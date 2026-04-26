import json

from domain.ports import LLMPort, ContextStorePort
from config import ORCHESTRATOR_MODEL
from .state import HorrocruxesState

_ROUTING_SYSTEM = """You are the routing and retrieval planner for a Harry Potter RAG system. Given a user query, you must output: which books to search, what to search for, and whether exhaustive completeness is required.

--- BOOK SELECTION ---
Analyze the full intent of the query, not just keywords:
- A query scoped to ONE book/event → activate only that book.
- A query that spans time, compares characters, tracks something "across the saga", asks for the "most" or "all" of something, or has multiple sub-questions touching different books → activate ALL relevant books, which may be all 7.
- Decompose compound queries: each sub-question may have a different scope. Take the UNION of all required books.
- When uncertain, include the book rather than exclude it.

--- RAG QUERY GENERATION ---
The index contains ~800-character narrative chunks: scenes, dialogue, action, description. Retrieval is by semantic similarity.
Your goal is to surface chunks where the answer physically appears in the text.

Generate 2–4 search strings that describe WHAT THE TEXT LOOKS LIKE when it contains the answer:
- Use concrete, narrative language: character names + actions + objects ("Hermione pointed her wand and whispered a spell")
- Cover different facets of the query so distinct relevant passages are retrieved
- Avoid abstract reformulations of the question itself

--- EXHAUSTIVE SEARCH ---
Set "exhaustive": true when the query demands a COMPLETE enumeration — missing even one item would make the answer wrong or misleading.
Signals that require exhaustive search:
- "all", "every", "list all", "how many total"
- "most used", "most common", "which one most often"
- tracking a recurring element across multiple books (e.g., all spells a character casts, all horcruxes, all appearances of an object)

When exhaustive is true, also provide:
- "required_keyword": one lowercase word or short phrase that MUST appear in every relevant chunk (the subject — e.g., "hermione", "horcrux", "harry"). This is an AND filter.

When exhaustive is false, set "required_keyword": "".

--- OUTPUT ---
Return ONLY valid JSON, no markdown, no explanation:
{"book_ids": [int, ...], "rag_queries": ["...", "..."], "exhaustive": false, "required_keyword": ""}"""


def make_orchestrator_node(llm: LLMPort, context_store: ContextStorePort):
    """Factory: returns a LangGraph node function with injected dependencies."""

    def orchestrator(state: HorrocruxesState) -> dict:
        contexts = context_store.load_all()

        books_digest = "\n\n".join(
            f"Book {ctx.book_id} — {ctx.title} ({ctx.short}):\n"
            f"  Characters/Places: {ctx.characters_and_places[:400]}\n"
            f"  Summary: {ctx.summary[:400]}"
            for ctx in contexts
        )

        user_prompt = (
            f"User query: {state['query']}\n\n"
            f"Book contexts:\n{books_digest}\n\n"
            'Return JSON: {"book_ids": [...], "rag_queries": [...]}'
        )

        raw = llm.chat(
            system=_ROUTING_SYSTEM,
            user=user_prompt,
            model=ORCHESTRATOR_MODEL,
        )

        try:
            clean = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            parsed = json.loads(clean)
            relevant_ids: list[int] = parsed["book_ids"]
            rag_queries: list[str] = parsed["rag_queries"]
            exhaustive: bool = bool(parsed.get("exhaustive", False))
            required_keyword: str = parsed.get("required_keyword", "")
        except (json.JSONDecodeError, KeyError):
            relevant_ids = list(range(1, 8))
            rag_queries = [state["query"]]
            exhaustive = False
            required_keyword = ""

        return {
            "book_contexts": contexts,
            "relevant_book_ids": relevant_ids,
            "rag_queries": rag_queries,
            "exhaustive_search": exhaustive,
            "required_keyword": required_keyword,
            "search_patterns": {},
            "book_responses": [],
            "exhaustive_lists": [],
        }

    return orchestrator
