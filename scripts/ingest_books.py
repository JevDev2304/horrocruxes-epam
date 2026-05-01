"""
One-time script: downloads .txt books from S3 → chunks → upserts into Pinecone.

Usage:
    python3 scripts/ingest_books.py --book-id 2
    python3 scripts/ingest_books.py --book-id 3
    ...
"""
import argparse
import hashlib
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
from langchain_text_splitters import RecursiveCharacterTextSplitter

load_dotenv()

from src.adapters.rag.pinecone_rag import PineconeRAGAdapter
from src.adapters.storage.s3_book_loader import S3BookLoaderAdapter
from src.domain.registry import BOOKS
from src.config import CHUNK_SIZE, CHUNK_OVERLAP, INGEST_BATCH_SIZE


def split_into_chapters(text: str) -> list[tuple[str, str]]:
    """
    Detects chapter titles: ALL-CAPS lines surrounded by blank lines on both sides,
    at least 300 lines apart from the previous chapter (filters newspaper headlines).
    Also strips page markers like 'Page | 3 Harry Potter...'.
    """
    # Remove page markers
    text = re.sub(r"Page \| \d+ Harry Potter[^\n]*\n", "", text)

    lines = text.split("\n")
    chapter_positions: list[tuple[int, str]] = []  # (line_index, title)

    for i, line in enumerate(lines):
        stripped = line.strip()
        # ALL CAPS, alphabetic only, isolated by blank lines on both sides, 3-50 chars
        if (
            stripped
            and stripped.isupper()
            and 3 <= len(stripped) <= 50
            and re.match(r"^[A-Z][A-Z\s]+$", stripped)
            and i > 0 and lines[i - 1].strip() == ""
            and i < len(lines) - 1 and lines[i + 1].strip() == ""
        ):
            # Filter newspaper headlines: must be >= 300 lines from previous chapter
            if not chapter_positions or (i - chapter_positions[-1][0]) >= 300:
                chapter_positions.append((i, stripped))

    if not chapter_positions:
        return [("Full Text", text)]

    # Build (chapter_title, chapter_body) pairs
    chapters: list[tuple[str, str]] = []
    for idx, (line_idx, title) in enumerate(chapter_positions):
        start = line_idx + 1
        end = chapter_positions[idx + 1][0] if idx + 1 < len(chapter_positions) else len(lines)
        body = "\n".join(lines[start:end]).strip()
        if body:
            chapters.append((title, body))

    return chapters


def chunk_chapters(chapters: list[tuple[str, str]], book_id: int, book_title: str) -> list[dict]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " "],
    )
    documents = []
    for chapter, body in chapters:
        for chunk in splitter.split_text(body):
            chunk_id = hashlib.md5(f"{book_id}:{chapter}:{chunk[:80]}".encode()).hexdigest()
            documents.append({
                "id": chunk_id,
                "content": chunk,
                "metadata": {"book_id": book_id, "book_title": book_title, "chapter": chapter},
            })
    return documents


def progress_bar(current: int, total: int, width: int = 30) -> str:
    filled = int(width * current / total)
    bar = "█" * filled + "░" * (width - filled)
    pct = current / total * 100
    return f"[{bar}] {current}/{total} ({pct:.0f}%)"


def ingest_book(book_id: int, loader: S3BookLoaderAdapter, rag: PineconeRAGAdapter) -> int:
    meta = BOOKS[book_id]
    start = time.time()

    print(f"\n{'='*55}")
    print(f"  Book {book_id}: {meta['title']}")
    print(f"{'='*55}")

    print(f"  [1/4] Downloading from S3...")
    raw_bytes = loader.load(book_id)
    text = raw_bytes.decode("utf-8", errors="replace")
    print(f"        {len(text):,} characters downloaded")

    print(f"  [2/4] Splitting into chapters...")
    chapters = split_into_chapters(text)
    print(f"        {len(chapters)} chapters found")

    print(f"  [3/4] Chunking text...")
    documents = chunk_chapters(chapters, book_id, meta["title"])
    print(f"        {len(documents)} chunks generated")

    print(f"  [4/4] Uploading to Pinecone...")
    total_batches = (len(documents) + INGEST_BATCH_SIZE - 1) // INGEST_BATCH_SIZE

    for batch_num, i in enumerate(range(0, len(documents), INGEST_BATCH_SIZE), 1):
        batch = documents[i : i + INGEST_BATCH_SIZE]
        uploaded = min(i + INGEST_BATCH_SIZE, len(documents))

        sys.stdout.write(f"\r        {progress_bar(uploaded, len(documents))}  batch {batch_num}/{total_batches}")
        sys.stdout.flush()

        rag.add_documents(batch)

    elapsed = time.time() - start
    print(f"\n\n  ✓ Done in {elapsed:.0f}s — {len(documents)} chunks indexed\n")
    return len(documents)


def main():
    parser = argparse.ArgumentParser(description="Ingest HP books from S3 into Pinecone")
    parser.add_argument("--book-id", type=int, required=True, help="Book to index (1-7)")
    args = parser.parse_args()

    loader = S3BookLoaderAdapter()
    rag = PineconeRAGAdapter()

    ingest_book(args.book_id, loader, rag)


if __name__ == "__main__":
    main()
