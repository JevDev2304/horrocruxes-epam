# 🧙‍♂️ Horrocruxes — Lambda RAG

Harry Potter multi-agent RAG system. Answers complex questions about the 7 HP books with precise citations, powered by LangGraph + Gemini + Pinecone, deployed as AWS Lambda.

---

## ✨ Features

* 🤖 **Multi-Agent LangGraph** — orchestrator decides which books to consult and which search mode to use; up to 7 book agents run in parallel; a consolidator synthesizes the final answer with citations
* 🔍 **Dual RAG Mode** — semantic top-k search for narrative questions; exhaustive keyword+pattern search for enumeration queries ("all spells", "most used", "how many total")
* 📚 **Full HP Coverage** — all 7 books indexed in Pinecone (~10,567 chunks), with chapter-level citations (PS → CoS → PoA → GoF → OotP → HBP → DH)
* 🔐 **API Key Auth** — `X-API-Key` header middleware; `/health` is public
* 📊 **Observability with Langfuse** — full trace per request: latency per node, token usage (input/output/total) per LLM call, errors
* 🧪 **LLM-as-a-Judge Tests** — DeepEval suite with DAG metric (completeness → clarity → citations) and GEval metric (correctness), 10 HP test cases

---

## 🛠 Tech Stack

* Python 3.11
* FastAPI + Mangum (ASGI → AWS Lambda)
* LangGraph (fan-out multi-agent orchestration)
* Google Gemini (`gemini-2.5-flash` for orchestrator/consolidator, `gemini-2.5-flash-lite` for book agents)
* Pinecone (integrated `llama-text-embed-v2` embeddings, ~10,567 chunks)
* AWS Lambda + Lambda Function URL
* AWS S3 (source books for ingestion)
* Langfuse (tracing and cost observability)
* DeepEval (LLM-as-a-judge evaluation)

---

## 🚀 Getting Started

```bash
pip install -r requirements-dev.txt

cp .env.example .env
# Fill in your API keys in .env

python3 src/main.py
# → http://localhost:8000
```

API will be available at:

```
http://localhost:8000
```

Verify with:

```bash
curl http://localhost:8000/health

curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-api-key" \
  -d '{"query": "What are all of Voldemort'\''s Horcruxes?"}'
```

---

## 🔐 Environment Configuration

Edit:

```bash
.env
```

Example:

```env
# LLM
GOOGLE_API_KEY=your-google-api-key

# Vector store
PINECONE_API_KEY=your-pinecone-api-key
PINECONE_INDEX=harry-potter-books
PINECONE_NAMESPACE=hp-books

# Security
API_KEY=your-secret-api-key

# Observability
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_HOST=https://us.cloud.langfuse.com

# Models (optional — have defaults)
ORCHESTRATOR_MODEL=gemini-2.5-flash
BOOK_AGENT_MODEL=gemini-2.5-flash-lite

# Ingestion only (not needed for runtime)
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
AWS_DEFAULT_REGION=us-east-1
S3_BUCKET=harry-potter-books-epam
```

---

## 🤖 Agent Architecture

Each query goes through a LangGraph pipeline with conditional fan-out:

```
POST /query
    ↓
Orchestrator — reads book summaries/characters, decides:
    ├─ which books to consult (1–7)
    ├─ RAG sub-queries to run
    └─ normal vs exhaustive mode
    ↓
Normal mode:
    ├─ book_agent_1 ──┐
    ├─ book_agent_3 ──┼──→ Consolidator → final answer + citations
    └─ book_agent_7 ──┘

Exhaustive mode (triggered by "all", "every", "most used", "how many"):
    ├─ book_agent_1..7 ──────────────────────────────┐
    └─ Pattern Generator                              │
            ↓ (generates Rowling-style phrases)       │
        list_extractor_1..7 ─────────────────────────┴→ Consolidator
```

**Normal mode** — semantic `top_k=6` search per book, deduplication by chapter, LLM extracts narrative answer.

**Exhaustive mode** — Pattern Generator creates natural phrases per book, List Extractors run `top_k=500` keyword search with AND logic (`required_keyword` must be present), Consolidator counts occurrences and ranks by frequency.

---

## 📊 Observability

Every request is traced end-to-end in **Langfuse**:

* Top-level trace: `horrocruxes-query` wraps the full LangGraph execution
* Per LLM call: input prompt, system prompt, output text, input/output/total tokens
* Latency per node (orchestrator, each book agent, consolidator)
* Errors and rate limits captured automatically
* Langfuse client is flushed after every HTTP response

Dashboard: [us.cloud.langfuse.com](https://us.cloud.langfuse.com)

---

## 🧪 Evaluation

10 HP test cases evaluated with DeepEval:

```bash
# 1. Fetch answers from the deployed Lambda
bash scripts/fetch_answers.sh

# 2. Run DAG metric (completeness → clarity → citations, threshold 0.7)
deepeval test run scripts/test_dag.py

# 3. Run GEval metric (correctness vs expected answer, threshold 0.7)
deepeval test run scripts/test_geval.py

# Results saved to:
reports/geval_results.json
```

**DAG scoring:**

| Result | Score |
|--------|-------|
| Incomplete | 0.0 |
| Unclear | 0.3 |
| No citations | 0.7 |
| Complete + clear + cited | 1.0 |

---

## ☁️ Deploy to AWS Lambda

Uses AWS SAM:

```bash
sam build

sam deploy --guided
# Prompts for: GeminiApiKey, PineconeApiKey, LangfuseSecretKey
```

Lambda config: Python 3.11 · 1024 MB · 300s timeout · Lambda Function URL

---

## 📚 Book Ingestion (one-time)

```bash
# Index each book from S3 into Pinecone
python3 scripts/ingest_books.py --book-id 1
# Repeat for book-id 2 through 7
```

Chunk size: 800 chars / 100 overlap · IDs are MD5-deterministic (re-ingestion is idempotent)

---

## 📡 Endpoints

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/health` | None | Health check |
| POST | `/query` | `X-API-Key` | Query the multi-agent RAG system |
