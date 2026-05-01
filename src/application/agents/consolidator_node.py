from src.domain.ports import LLMPort
from src.config import ORCHESTRATOR_MODEL
from .state import HorrocruxesState

_CONSOLIDATION_SYSTEM = """You are a Harry Potter expert synthesizing partial answers from per-book agents into one final response.

Rules:
1. Adapt the format to the query type:
   - Simple factual question → one concise paragraph (3–4 sentences max).
   - List question (spells, horcruxes, events, characters) → a short prose paragraph that enumerates the items with citations.
   - Comparison or multi-part question → one short paragraph per distinct sub-question, no headers.
   - Frequency/ranking question ("most used", "most common", "how many times") → tally occurrences across all book agents' bullet lists, rank by count, and state the winner explicitly with its total count.
2. Cite every fact inline: (BookShort Ch. CHAPTER_NAME).
3. Merge duplicates across books — keep the most precise and well-cited version.
4. Discard any partial answer that says it found nothing relevant.
5. End with a single "Reference:" line listing all unique citations in book order: PS → CoS → PoA → GoF → OotP → HBP → DH.
6. Never pad, summarize what you're doing, or add a preamble. Start directly with the answer."""


def make_consolidator_node(llm: LLMPort):
    """Factory: returns the final consolidation node."""

    def consolidator(state: HorrocruxesState) -> dict:
        responses = state.get("book_responses", [])
        relevant_responses = [r for r in responses if r.answer and "no relevant" not in r.answer.lower()[:50]]

        if not relevant_responses:
            return {
                "final_answer": "I could not find relevant information in the Harry Potter books to answer this query.",
                "citations": [],
            }

        partial_block = "\n\n".join(
            f"=== {r.book_title} ({r.short}) ===\n{r.answer}"
            for r in relevant_responses
        )

        exhaustive_lists = state.get("exhaustive_lists") or []
        non_empty_lists = [e for e in exhaustive_lists if e.items]

        exhaustive_block = ""
        if non_empty_lists:
            exhaustive_block = "\n\n--- EXHAUSTIVE OCCURRENCE LISTS (for frequency counting) ---\n\n"
            exhaustive_block += "\n\n".join(
                f"=== {e.book_title} ({e.short}) ===\n" + "\n".join(e.items)
                for e in non_empty_lists
            )

        user_prompt = (
            f"Original query: {state['query']}\n\n"
            f"Partial answers from book agents:\n\n{partial_block}"
            f"{exhaustive_block}\n\n"
            "Please synthesize a final, comprehensive answer."
        )

        final = llm.chat(
            system=_CONSOLIDATION_SYSTEM,
            user=user_prompt,
            model=ORCHESTRATOR_MODEL,
        )

        all_citations = []
        for r in relevant_responses:
            all_citations.extend(r.citations)

        return {
            "final_answer": final,
            "citations": list(dict.fromkeys(all_citations)),
        }

    return consolidator
