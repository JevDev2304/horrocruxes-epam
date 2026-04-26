from domain.models import ExhaustiveListOutput, RetrievedChunk
from domain.ports import LLMPort, VectorStorePort
from config import BOOK_AGENT_MODEL, BOOKS
from .state import HorrocruxesState

_EXTRACTOR_SYSTEM = """You are a specialist analyst for the book "{book_title}". You receive text passages and a query that requires complete enumeration.

Your ONLY task: produce a bullet list of every distinct instance relevant to the query found across the passages. Do not narrate, do not summarize — only list.

Format:
- ({short} Ch. CHAPTER_NAME) spell/item/event: one-line description

Rules:
- One bullet per occurrence. The same spell cast in 3 chapters = 3 bullets.
- Include ALL instances, even repetitions — frequency data matters for the final answer.
- Skip passages with nothing relevant — do not add empty bullets.
- No preamble, no conclusion. Only the bullet list."""


def _format_chunks(chunks: list[RetrievedChunk]) -> str:
    parts = []
    for i, c in enumerate(chunks, 1):
        parts.append(f"[{i}] Chapter: {c.chapter}\n{c.content}")
    return "\n\n---\n\n".join(parts)


def make_list_extractor_node(book_id: int, llm: LLMPort, rag: VectorStorePort):
    """Factory: returns a LangGraph node that does exhaustive enumeration for one book."""

    book_meta = BOOKS[book_id]
    book_title = book_meta["title"]
    short = book_meta["short"]

    def list_extractor(state: HorrocruxesState) -> dict:
        if not state.get("exhaustive_search") or book_id not in state["relevant_book_ids"]:
            return {"exhaustive_lists": []}

        patterns = (state.get("search_patterns") or {}).get(book_id, [])
        required_keyword = state.get("required_keyword", "")

        if not patterns:
            return {"exhaustive_lists": []}

        chunks = rag.keyword_search(
            keywords=patterns,
            book_id=book_id,
            required_keyword=required_keyword,
        )

        if not chunks:
            return {"exhaustive_lists": []}

        context_text = _format_chunks(chunks)
        system_prompt = _EXTRACTOR_SYSTEM.format(book_title=book_title, short=short)
        user_prompt = (
            f"Query: {state['query']}\n\n"
            f"Passages from {book_title}:\n\n{context_text}"
        )

        raw = llm.chat(
            system=system_prompt,
            user=user_prompt,
            model=BOOK_AGENT_MODEL,
        )

        items = [line.strip() for line in (raw or "").splitlines() if line.strip().startswith("-")]

        return {
            "exhaustive_lists": [
                ExhaustiveListOutput(
                    book_id=book_id,
                    book_title=book_title,
                    short=short,
                    items=items,
                )
            ]
        }

    list_extractor.__name__ = f"list_extractor_{book_id}"
    return list_extractor
