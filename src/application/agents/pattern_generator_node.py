from langgraph.types import Send

from src.domain.ports import LLMPort
from src.config import ORCHESTRATOR_MODEL
from .state import HorrocruxesState

_PATTERN_SYSTEM = """You are an expert in J.K. Rowling's writing style across the Harry Potter series.

Given a query that requires exhaustive enumeration, your task is to generate the SHORT PHRASES that J.K. Rowling typically writes in the text when the event described in the query is happening.

These phrases will be used as substring search terms against the raw book text in a vector database, so they must:
- Be short (2–6 words)
- Appear LITERALLY in the text when the event occurs
- Reflect Rowling's actual narrative patterns for that book

Focus on SUBJECT + ACTION patterns. For example:
- For "spells Hermione casts" → "Hermione said", "Hermione whispered", "Hermione pointed", "Hermione cried", "said Hermione"
- For "times Harry spoke with Dumbledore" → "said Harry", "Harry asked", "Dumbledore said", "Harry told Dumbledore"
- For "horcrux discoveries" → "was a Horcrux", "had been a Horcrux", "another Horcrux"

Return ONLY the phrases, one per line, no explanation, no bullets, no numbering."""


def make_pattern_generator_node(llm: LLMPort, books: dict[int, dict]):
    """Factory: single node that generates per-book writing patterns for exhaustive queries."""

    def pattern_generator(state: HorrocruxesState) -> dict:
        if not state.get("exhaustive_search"):
            return {"search_patterns": {}}

        query = state["query"]
        required_keyword = state.get("required_keyword", "")
        patterns: dict[int, list[str]] = {}

        for book_id in state["relevant_book_ids"]:
            book_title = books[book_id]["title"]

            user_prompt = (
                f"Query: {query}\n"
                f"Book: {book_title}\n"
                f"Subject (must appear in every relevant passage): \"{required_keyword}\"\n\n"
                "Generate 6–10 short phrases that J.K. Rowling writes in this book "
                "when the event described in the query is happening. "
                "Only output the phrases, one per line."
            )

            raw = llm.chat(
                system=_PATTERN_SYSTEM,
                user=user_prompt,
                model=ORCHESTRATOR_MODEL,
            )

            book_patterns = [
                line.strip().strip("-•").strip()
                for line in (raw or "").splitlines()
                if line.strip() and not line.strip().startswith("#")
            ]
            patterns[book_id] = book_patterns

        return {"search_patterns": patterns}

    return pattern_generator
