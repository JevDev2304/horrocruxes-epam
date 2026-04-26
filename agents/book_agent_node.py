from domain.models import BookAgentOutput, RetrievedChunk
from domain.ports import LLMPort, VectorStorePort
from config import BOOK_AGENT_MODEL, TOP_K, BOOKS
from .state import HorrocruxesState

_AGENT_SYSTEM = """You are a specialist analyst for the book "{book_title}". You receive retrieved passages and a user query.

Your task:
1. Extract every piece of information in the passages that is relevant to the query.
2. Report what the passages show — including actions, dialogue, descriptions, and context.
3. Cite every fact: ({short} Ch. CHAPTER_NAME).
4. If the passages contain no relevant information at all, say "No relevant information found." in one sentence.

Important principles:
- Extract information that is SHOWN in the text, even if not stated explicitly. If a character participates in an action described in the passage, report it.
- Do not fabricate facts, but do not be overly literal either — use the full context of each passage.
- If the query asks for a list (spells, events, characters), report every item you find across all passages.
- Keep your answer focused and factual. No lengthy preamble."""

def _format_chunks(chunks: list[RetrievedChunk]) -> str:
    if not chunks:
        return "No relevant passages found in this book."
    parts = []
    for i, c in enumerate(chunks, 1):
        parts.append(
            f"[{i}] Chapter: {c.chapter}\n{c.content}"
        )
    return "\n\n---\n\n".join(parts)


def make_book_agent_node(book_id: int, llm: LLMPort, rag: VectorStorePort):
    """Factory: returns a LangGraph node function for one specific book."""

    book_meta = BOOKS[book_id]
    book_title = book_meta["title"]
    short = book_meta["short"]

    def book_agent(state: HorrocruxesState) -> dict:
        # Skip if orchestrator didn't select this book
        if book_id not in state["relevant_book_ids"]:
            return {"book_responses": []}

        query = state["query"]
        rag_queries = state.get("rag_queries") or [query]

        seen_chapters: set[str] = set()
        chunks: list[RetrievedChunk] = []
        for q in rag_queries:
            for c in rag.search(query=q, book_id=book_id, top_k=TOP_K):
                key = f"{c.chapter}:{c.content[:80]}"
                if key not in seen_chapters:
                    seen_chapters.add(key)
                    chunks.append(c)

        context_text = _format_chunks(chunks)
        system_prompt = _AGENT_SYSTEM.format(book_title=book_title, short=short)

        user_prompt = (
            f"Query: {query}\n\n"
            f"Retrieved passages from {book_title}:\n\n{context_text}"
        )

        answer = llm.chat(
            system=system_prompt,
            user=user_prompt,
            model=BOOK_AGENT_MODEL,
        )

        citations = [
            f"{short} Ch. {c.chapter}" for c in chunks if c.chapter
        ]

        return {
            "book_responses": [
                BookAgentOutput(
                    book_id=book_id,
                    book_title=book_title,
                    short=short,
                    answer=answer,
                    citations=list(dict.fromkeys(citations)),
                    chunks_used=chunks,
                )
            ]
        }

    # Give the node a unique name for LangGraph
    book_agent.__name__ = f"book_agent_{book_id}"
    return book_agent
