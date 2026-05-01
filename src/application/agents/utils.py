import json

from src.domain.models import RetrievedChunk


def format_chunks(chunks: list[RetrievedChunk]) -> str:
    if not chunks:
        return "No relevant passages found in this book."
    parts = []
    for i, c in enumerate(chunks, 1):
        parts.append(f"[{i}] Chapter: {c.chapter}\n{c.content}")
    return "\n\n---\n\n".join(parts)


def parse_orchestrator_json(raw: str, fallback_query: str) -> dict:
    try:
        clean = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        parsed = json.loads(clean)
        return {
            "book_ids": parsed["book_ids"],
            "rag_queries": parsed["rag_queries"],
            "exhaustive": bool(parsed.get("exhaustive", False)),
            "required_keyword": parsed.get("required_keyword", ""),
        }
    except (json.JSONDecodeError, KeyError):
        return {
            "book_ids": list(range(1, 8)),
            "rag_queries": [fallback_query],
            "exhaustive": False,
            "required_keyword": "",
        }
