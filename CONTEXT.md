# HORROCRUXES — Contexto del Proyecto

## Stack

| Componente | Tecnología |
|---|---|
| Orquestación | LangGraph (`Send` API, fan-out paralelo) |
| LLM Orquestador / Consolidador / Pattern Generator | Gemini 2.5 Pro |
| LLM Book Agents / List Extractors | Gemini 2.5 Flash |
| Vector store | Pinecone (llama-text-embed-v2, integrated) |
| API | FastAPI + Mangum (Lambda) |
| SDK Gemini | `google-genai` ≥ 1.0.0 |

---

## Arquitectura del grafo LangGraph

### Modo normal

```
orchestrator → book_agent_1..7 (paralelo) → consolidator
```

### Modo exhaustivo (queries de completitud)

```
orchestrator → book_agent_1..7 (paralelo) ──────────────┐
            └→ pattern_generator                          │
                    └→ list_extractor_1..7 (paralelo) ───┤
                                                          ▼
                                                     consolidator
```

---

## Nodos del grafo

### `orchestrator_node.py` — Gemini 2.5 Pro
- Lee `knowledge_base/*.txt` (400 chars por libro)
- Decide qué libros activar, genera 2–4 sub-queries RAG
- Detecta si la query requiere modo exhaustivo
- Emite `exhaustive: bool` + `required_keyword: str`
- JSON output: `{"book_ids": [...], "rag_queries": [...], "exhaustive": bool, "required_keyword": ""}`

### `book_agent_node.py` × 7 — Gemini 2.5 Flash
- Búsqueda semántica top-k=6 por cada sub-query RAG
- Deduplica chunks entre queries
- Respuesta narrativa con citas `(Short Ch. CHAPTER_NAME)`
- Siempre corre (modo normal y exhaustivo)

### `pattern_generator_node.py` — Gemini 2.5 Pro *(solo exhaustivo)*
- Un único nodo que corre después del orchestrator
- Genera frases de escritura de J.K. Rowling por libro
- Ejemplo para "spells Hermione casts": `"Hermione said"`, `"Hermione whispered"`, `"said Hermione"`
- Output: `search_patterns: {book_id: [patrones]}`

### `list_extractor_node.py` × 7 — Gemini 2.5 Flash *(solo exhaustivo)*
- Recibe `search_patterns[book_id]` del pattern generator
- `keyword_search(patterns, required_keyword)` — lógica AND en Pinecone
- Produce bullet list de ocurrencias individuales
- Output: `exhaustive_lists: [ExhaustiveListOutput]`

### `consolidator_node.py` — Gemini 2.5 Pro
- Recibe respuestas narrativas de book agents
- Recibe (si exhaustivo) listas de ocurrencias de list extractors
- Cuenta frecuencias cuando aplica
- Produce respuesta final con citas ordenadas

---

## Estado (`HorrocruxesState`)

```python
query: str
book_contexts: list[BookContext]
relevant_book_ids: list[int]
rag_queries: list[str]
exhaustive_search: bool
required_keyword: str
search_patterns: dict                          # {book_id: [patrones]}
book_responses: Annotated[list, operator.add]  # fan-in de book agents
exhaustive_lists: Annotated[list, operator.add]  # fan-in de list extractors
final_answer: str
citations: list[str]
```

---

## Búsqueda en Pinecone

### `search(query, book_id, top_k)` — semántica
- Pinecone `index.search()` con `filter: {"book_id": book_id}`
- Usado por book agents

### `keyword_search(keywords, book_id, required_keyword)` — AND logic
- Para cada keyword: `index.search(top_k=500)`
- Filtra en memoria: chunk debe contener `required_keyword` AND al menos un keyword
- Usado por list extractors en modo exhaustivo

---

## Pinecone

- **Index:** `harry-potter-books`
- **Namespace:** `hp-books`
- **Embedding:** `llama-text-embed-v2` (integrated, 768 dims, cosine)
- **Chunk size:** 800 chars / 100 overlap
- **Metadata por chunk:** `book_id`, `book_title`, `chapter`, `text`

---

## Variables de entorno

```env
GOOGLE_API_KEY=...
PINECONE_API_KEY=...
AWS_ACCESS_KEY_ID=...          # solo ingesta
AWS_SECRET_ACCESS_KEY=...      # solo ingesta
AWS_DEFAULT_REGION=us-east-1
S3_BUCKET=harry-potter-books-epam
BOOK_AGENT_MODEL=gemini-2.5-flash-preview-04-17
ORCHESTRATOR_MODEL=gemini-2.5-pro-preview-03-25
```

---

## Lambda

- Handler: `adapters.api.lambda_handler.handler`
- Mangum wrappea FastAPI → Lambda + API Gateway
- Timeout recomendado: 300 segundos
- Incluir `knowledge_base/` en el package (requerido por `FileContextAdapter`)
- `boto3` ya viene en el runtime de Lambda — no incluir en el package

---

## Comandos

```bash
# Servidor local
python3 main.py

# Streamlit UI
STREAMLIT_BROWSER_GATHER_USAGE_STATS=false streamlit run scripts/app.py --server.port 8501

# Tests del hackathon
python3 scripts/run_tests.py N          # test N (1-5)
python3 scripts/run_tests.py N --debug  # con debug del orchestrator

# Ingesta
python3 scripts/ingest_books.py --book-id N

# Smoke tests
pytest tests/test_api.py -v
```

---

## Resultados actuales

| # | Pregunta | Estado |
|---|----------|--------|
| 1 | Invisibility Cloak + Marauder's Map | ✅ |
| 2 | All Voldemort's Horcruxes | ✅ |
| 3 | Snape vs Draco evolution | ✅ |
| 4 | Hermione spells PoA + most used | ✅ |
| 5 | Everything about Hogwarts | ✅ |
