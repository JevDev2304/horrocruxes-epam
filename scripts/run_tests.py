"""
Runs the 5 hackathon test cases and prints results.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

from adapters.llm.gemini_llm import GeminiLLMAdapter
from adapters.rag.pinecone_rag import PineconeRAGAdapter
from adapters.context.file_context import FileContextAdapter
from application.query_use_case import QueryUseCase

QUERIES = [
    "What did Harry use to sneak around Hogwarts at night?",
    "What are all of Voldemort's Horcruxes, in which book is each one discovered, and how was it destroyed?",
    "Compare the evolution of Snape and Draco Malfoy throughout the saga. At what key moments do their paths diverge from Voldemort's?",
    "What are all the spells Hermione uses in Prisoner of Azkaban? Which one does she use most often throughout the series?",
    "Tell me everything about Hogwarts: who founded it, what are the houses, what secret places does it have, and what important events took place there?",
]

SEP = "=" * 65

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    debug = "--debug" in sys.argv
    n = int(args[0]) if args else 1
    query = QUERIES[n - 1]

    llm = GeminiLLMAdapter()
    rag = PineconeRAGAdapter()
    ctx = FileContextAdapter()
    handler = QueryUseCase(llm=llm, rag=rag, context_store=ctx)

    print(SEP)
    print(f"TEST {n}/{len(QUERIES)}")
    print(f"Q: {query}")
    print(SEP)

    if debug:
        from config import BOOKS, TOP_K
        import json as _json

        # Show what orchestrator generates
        from adapters.context.file_context import FileContextAdapter as _FC
        from config import ORCHESTRATOR_MODEL
        _ctxs = _FC().load_all()
        _digest = "\n\n".join(
            f"Book {c.book_id} — {c.title} ({c.short}):\n"
            f"  Characters/Places: {c.characters_and_places[:400]}\n"
            f"  Summary: {c.summary[:400]}"
            for c in _ctxs
        )
        _user_prompt = (
            f"User query: {query}\n\nBook contexts:\n{_digest}\n\n"
            'Return JSON: {"book_ids": [...], "rag_queries": [...], "exhaustive": false, "keywords": []}'
        )
        from agents.orchestrator_node import _ROUTING_SYSTEM
        _raw = llm.chat(system=_ROUTING_SYSTEM, user=_user_prompt, model=ORCHESTRATOR_MODEL)
        print("ORCHESTRATOR RAW OUTPUT:")
        print(_raw)
        try:
            _clean = _raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            _parsed = _json.loads(_clean)
            rag_queries = _parsed["rag_queries"]
            exhaustive = _parsed.get("exhaustive", False)
            keywords = _parsed.get("keywords", [])
        except Exception:
            rag_queries = [query]
            exhaustive = False
            keywords = []
        print(f"\nRAG QUERIES ({len(rag_queries)}):")
        for q in rag_queries:
            print(f"  - {q}")
        print(f"\nEXHAUSTIVE SEARCH: {exhaustive}")
        if keywords:
            print(f"KEYWORDS: {keywords}")
        print(SEP)

        print("\nDEBUG: CHUNKS FOR BOOK 3 (PoA)")
        seen = set()
        all_chunks = []
        if exhaustive and keywords:
            print(f"  Mode: keyword scan {keywords}")
            all_chunks = rag.keyword_search(keywords=keywords, book_id=3)
            print(f"Total unique chunks via keyword scan: {len(all_chunks)}")
        else:
            for q in rag_queries:
                chunks = rag.search(query=q, book_id=3, top_k=TOP_K)
                print(f"\n  Query: '{q}' → {len(chunks)} chunks")
                for c in chunks:
                    key = f"{c.chapter}:{c.content[:80]}"
                    marker = " (NEW)" if key not in seen else " (dup)"
                    seen.add(key)
                    print(f"    score={c.score:.3f} | chapter={c.chapter}{marker}")
                    if "(NEW)" in marker:
                        all_chunks.append(c)
            print(f"\nTotal unique chunks for PoA: {len(all_chunks)}")
        print(SEP)
        return

    result = handler.handle(query)

    print(f"Books consulted: {result.books_consulted}")
    print()
    print("ANSWER:")
    print(result.final_answer)
    print()
    print("Citations:", result.citations[:6])

if __name__ == "__main__":
    main()
