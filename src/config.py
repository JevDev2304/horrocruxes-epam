import os

# Models
BOOK_AGENT_MODEL = os.environ.get("BOOK_AGENT_MODEL", "gemini-2.5-flash-lite-preview-06-17")
ORCHESTRATOR_MODEL = os.environ.get("ORCHESTRATOR_MODEL", "gemini-2.5-flash-preview-04-17")

# S3
S3_BUCKET = os.environ.get("S3_BUCKET", "harry-potter-books-epam")
S3_PREFIX = os.environ.get("S3_PREFIX", "")

# Pinecone
PINECONE_INDEX = os.environ.get("PINECONE_INDEX", "harry-potter-books")
PINECONE_NAMESPACE = os.environ.get("PINECONE_NAMESPACE", "hp-books")

# RAG
CHUNK_SIZE = 800
CHUNK_OVERLAP = 100
TOP_K = 6
INGEST_BATCH_SIZE = int(os.environ.get("INGEST_BATCH_SIZE", 96))
