import os
from pathlib import Path

BASE_DIR = Path(__file__).parent

BOOKS: dict[int, dict] = {
    1: {
        "title": "Harry Potter and the Philosopher's Stone",
        "short": "PS",
        "s3_file": "Book1.txt",
        "characters_file": "book_1_characters.txt",
        "summary_file": "book_1_summary.txt",
    },
    2: {
        "title": "Harry Potter and the Chamber of Secrets",
        "short": "CoS",
        "s3_file": "Book2.txt",
        "characters_file": "book_2_characters.txt",
        "summary_file": "book_2_summary.txt",
    },
    3: {
        "title": "Harry Potter and the Prisoner of Azkaban",
        "short": "PoA",
        "s3_file": "Book3.txt",
        "characters_file": "book_3_characters.txt",
        "summary_file": "book_3_summary.txt",
    },
    4: {
        "title": "Harry Potter and the Goblet of Fire",
        "short": "GoF",
        "s3_file": "Book4.txt",
        "characters_file": "book_4_characters.txt",
        "summary_file": "book_4_summary.txt",
    },
    5: {
        "title": "Harry Potter and the Order of the Phoenix",
        "short": "OotP",
        "s3_file": "Book5.txt",
        "characters_file": "book_5_characters.txt",
        "summary_file": "book_5_summary.txt",
    },
    6: {
        "title": "Harry Potter and the Half-Blood Prince",
        "short": "HBP",
        "s3_file": "Book6.txt",
        "characters_file": "book_6_characters.txt",
        "summary_file": "book_6_summary.txt",
    },
    7: {
        "title": "Harry Potter and the Deathly Hallows",
        "short": "DH",
        "s3_file": "Book7.txt",
        "characters_file": "book_7_characters.txt",
        "summary_file": "book_7_summary.txt",
    },
}

KNOWLEDGE_BASE_DIR = BASE_DIR / "knowledge_base"

# Models
BOOK_AGENT_MODEL = os.environ.get("BOOK_AGENT_MODEL", "gemini-2.5-flash-preview-04-17")
ORCHESTRATOR_MODEL = os.environ.get("ORCHESTRATOR_MODEL", "gemini-2.5-pro-preview-03-25")

# S3
S3_BUCKET = os.environ.get("S3_BUCKET", "harry-potter-books-epam")
S3_PREFIX = os.environ.get("S3_PREFIX", "")

# Pinecone
PINECONE_INDEX = "harry-potter-books"
PINECONE_NAMESPACE = "hp-books"

# RAG
CHUNK_SIZE = 800
CHUNK_OVERLAP = 100
TOP_K = 6
