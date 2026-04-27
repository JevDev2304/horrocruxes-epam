# HORROCRUXES

Sistema multi-agente para responder preguntas complejas sobre los 7 libros de Harry Potter.
Construido con **LangGraph + Gemini + Pinecone** bajo **arquitectura hexagonal**.

---

## Tabla de contenidos

1. [Planteamiento inicial](#planteamiento-inicial)
2. [Cómo funciona el sistema](#cómo-funciona-el-sistema)
3. [Cómo funciona el RAG en profundidad](#cómo-funciona-el-rag-en-profundidad)
4. [Arquitectura](#arquitectura)
5. [Estructura de archivos](#estructura-de-archivos)
6. [Stack tecnológico](#stack-tecnológico)
7. [Modos de búsqueda](#modos-de-búsqueda)
8. [Variables de entorno](#variables-de-entorno)
9. [Instalación y uso local](#instalación-y-uso-local)
10. [API](#api)
11. [Despliegue en AWS Lambda](#despliegue-en-aws-lambda)
12. [Scripts de utilidad](#scripts-de-utilidad)
13. [Resultados de los tests](#resultados-de-los-tests)

---

## Planteamiento inicial

El reto era responder preguntas complejas sobre los 7 libros de Harry Potter de forma precisa, citando fuentes y sin alucinaciones. El problema tiene dos dimensiones que se contradicen:

- **Amplitud**: una pregunta como *"What are all of Hermione's spells?"* requiere revisar miles de páginas — ningún modelo puede tener todo eso en contexto.
- **Precisión**: respuestas genéricas o fabricadas no son aceptables — cada hecho debe provenir de un pasaje real del libro.

La solución elegida fue un **sistema multi-agente con RAG (Retrieval-Augmented Generation)**:

1. Un agente orquestador decide **qué buscar y dónde**, sin leer los libros enteros.
2. Un agente especializado por libro hace **búsqueda vectorial** en Pinecone para recuperar solo los fragmentos relevantes.
3. Para preguntas de enumeración completa, un segundo flujo paralelo hace **búsqueda exhaustiva por keywords** para no omitir ninguna ocurrencia.
4. Un consolidador sintetiza todas las respuestas parciales en una única respuesta final con citas.

Todo corre sobre **AWS Lambda** para ser stateless, escalable y sin infraestructura permanente.

---

## Cómo funciona el sistema

### 1. La petición llega a AWS

```
Cliente
  │  POST /query  { "query": "..." }
  │  X-API-Key: ...
  ▼
Lambda Function URL  (AWS)
  │
  ▼
adapters/api/lambda_handler.py
  │  Mangum traduce el evento Lambda → request HTTP estándar (ASGI)
  ▼
adapters/api/fastapi_app.py
  │  Middleware: valida X-API-Key → 401 si falla
  │  Pydantic valida el body (QueryRequest) → 400 si query vacía
  ▼
application/query_use_case.py  →  handle(query)
```

**Mangum** es el puente entre el mundo Lambda (eventos JSON) y el mundo ASGI (FastAPI). Sin él habría que reimplementar el routing HTTP desde cero.

---

### 2. El estado compartido del grafo

Antes de arrancar el grafo, `QueryUseCase` inicializa un `HorrocruxesState` vacío:

```python
{
    "query": "What spells does Hermione use?",
    "relevant_book_ids": [],   # el orquestador decide cuáles libros
    "rag_queries": [],         # sub-queries para buscar en Pinecone
    "exhaustive_search": False,
    "required_keyword": "",
    "book_responses": [],      # cada book_agent escribe aquí (fan-out)
    "exhaustive_lists": [],    # solo en modo exhaustivo
    "final_answer": "",
}
```

Este estado viaja a través de todos los nodos. LangGraph lo fusiona automáticamente — los campos con `Annotated[list, operator.add]` se acumulan en paralelo sin race conditions.

---

### 3. Nodo 1 — Orquestador

**Archivo:** `application/agents/orchestrator_node.py` | **Modelo:** `gemini-2.5-pro`

Recibe la query y el resumen de los 7 libros (personajes, lugares, sinopsis) y devuelve JSON estructurado:

```json
{
  "book_ids": [3],
  "rag_queries": [
    "Hermione whispered a spell pointing her wand",
    "Hermione cast charm incantation"
  ],
  "exhaustive": false,
  "required_keyword": ""
}
```

El orquestador es quien decide el **modo** (normal o exhaustivo) basándose en señales como `"all"`, `"every"`, `"most often"`, `"list all"`.

---

### 4. Fan-out — Los agentes corren en paralelo

```python
def _orchestrator_fan_out(state):
    sends = [Send(f"book_agent_{id}", state) for id in state["relevant_book_ids"]]
    if state["exhaustive_search"]:
        sends.append(Send("pattern_generator", state))
    return sends
```

Si el orquestador activó los libros 1, 3 y 7, los tres `book_agent` corren **simultáneamente**.

---

### MODO NORMAL — Pregunta sencilla

**Ejemplo:** *"What did Harry use to sneak around Hogwarts?"*

```
orchestrator  →  book_agent_1 ──┐
              →  book_agent_3 ──┼──→  consolidator  →  respuesta
              →  book_agent_7 ──┘
```

Cada `book_agent` (`application/agents/book_agent_node.py`):

1. Llama a `rag.search(query=q, book_id=N, top_k=6)` para cada sub-query del orquestador.
2. Deduplica chunks por `(chapter, content[:80])` para no repetir pasajes.
3. Pasa los chunks al LLM con instrucciones de extraer y citar cada hecho.

**Modelo book agents:** `gemini-2.5-flash` (más rápido y barato para los 7 en paralelo).

---

### MODO EXHAUSTIVO — Pregunta de enumeración completa

**Ejemplo:** *"What are ALL the spells Hermione uses throughout the series?"*

```
orchestrator  →  book_agent_1..7  ──────────────────────────────┐
              →  pattern_generator                               │
                      │                                          │
                      ▼                                          │
              list_extractor_1..7  ────────────────────────────┐ │
                                                               ▼ ▼
                                                         consolidator
```

**Pattern Generator** (`pattern_generator_node.py`): genera las frases literales que Rowling escribe cuando ocurre el evento:
```
"Hermione said", "Hermione whispered", "Hermione pointed", "Hermione cried"
```

**List Extractor** (`list_extractor_node.py`): usa `keyword_search` con lógica AND — el chunk debe contener `required_keyword` Y al menos uno de los patrones. El LLM produce un bullet por ocurrencia individual, incluyendo repeticiones (la frecuencia importa).

---

### 5. Consolidador — La respuesta final

**Archivo:** `application/agents/consolidator_node.py` | **Modelo:** `gemini-2.5-pro`

Recibe todas las respuestas parciales y sintetiza:
- Fusiona duplicados entre libros
- Mantiene citas precisas por capítulo
- En modo exhaustivo: cuenta ocurrencias y determina frecuencias

---

## Cómo funciona el RAG en profundidad

### Fase 1 — Ingesta (una sola vez, offline)

```
S3 (.txt) → split_into_chapters() → RecursiveCharacterTextSplitter → Pinecone upsert
```

**Detección de capítulos** (`scripts/ingest_books.py`): el script busca líneas en MAYÚSCULAS completas, aisladas por líneas vacías, de 3–50 caracteres, con al menos 300 líneas de distancia respecto al capítulo anterior (para no confundir titulares de periódico dentro de la narrativa).

**Chunking**: cada capítulo se parte con `RecursiveCharacterTextSplitter` — `CHUNK_SIZE=800` caracteres, `CHUNK_OVERLAP=100`. Intenta cortar en `\n\n` → `\n` → `. ` → espacio. Preserva párrafos completos. ID determinista via MD5:

```python
chunk_id = md5(f"{book_id}:{chapter}:{chunk[:80]}")  # re-ingestar es idempotente
```

**Upsert a Pinecone**: el record se manda como `{"_id": id, "text": chunk, "book_id": N, "chapter": "..."}`. Pinecone ve el campo `text` y **genera el embedding automáticamente** con `llama-text-embed-v2` (1536 dims). No hay llamada externa a ninguna API de embeddings.

Total indexado: ~10,567 chunks para los 7 libros.

---

### Fase 2 — Búsqueda semántica (modo normal)

```python
self._index.search(
    namespace="hp-books",
    query={
        "inputs": {"text": "How does Lupin teach Harry about boggarts?"},
        "top_k": 6,
        "filter": {"book_id": {"$eq": 3}},  # pre-filtra por libro antes de ANN
    },
    fields=["text", "book_id", "book_title", "chapter"],
)
```

Pinecone internamente:
1. Embeds el texto del query con `llama-text-embed-v2` (mismo modelo que los chunks)
2. Aplica el filtro de metadata `book_id == 3`
3. Ejecuta **ANN (Approximate Nearest Neighbor)** por similitud coseno en ese subconjunto
4. Devuelve los 6 hits con `_score` (0.0–1.0)

Resultado: 6 pasajes del libro que hablan del tema más similar semánticamente al query, aunque no usen las mismas palabras exactas.

**Deduplicación en el book agent** (`book_agent_node.py:40`):

```python
key = f"{c.chapter}:{c.content[:80]}"
if key not in seen_chapters:
    seen_chapters.add(key)
    chunks.append(c)
```

El orquestador puede generar múltiples `rag_queries` para un libro. El agente itera sobre todas y la deduplicación evita que el mismo pasaje aparezca dos veces en el contexto del LLM.

---

### Fase 3 — Búsqueda exhaustiva por keywords (modo exhaustivo)

Para queries como *"¿cuántas veces se usa Wingardium Leviosa?"*, la búsqueda semántica falla porque devuelve solo 6 resultados — pero se necesitan **todos**.

```python
for keyword in ["Wingardium Leviosa", "levitation spell", "wingardium"]:
    results = index.search(..., query={"inputs": {"text": keyword}, "top_k": 500})
    for hit in results:
        text_lower = hit.text.lower()
        if "wingardium" not in text_lower:       # required_keyword: AND obligatorio
            continue
        if not any(kw in text_lower for kw in lower_keywords):  # al menos una keyword
            continue
        if text[:80] in seen:                    # dedup
            continue
        chunks.append(hit)
```

Lógica de filtrado:
- **`required_keyword`** (AND): el chunk **debe** contener literalmente esa palabra. Descarta falsos positivos semánticos — chunks sobre "Alohomora" que sean semánticamente parecidos a "levitación".
- **`any(kw in text)`** (OR): basta con que aparezca una de las variantes generadas por el Pattern Generator.
- **Dedup por `text[:80]`**: evita duplicados entre las múltiples búsquedas por keyword.

---

### Diferencia clave entre los dos modos de RAG

| | Semántico (normal) | Keyword (exhaustivo) |
|---|---|---|
| Método | ANN por similitud coseno | ANN + filtro de texto en memoria |
| `top_k` | 6 por query | 500 por keyword |
| Objetivo | Los más relevantes | Todos los que contengan el término |
| Uso | Preguntas de comprensión, análisis | Conteos, listas completas |
| Falsos positivos | Posibles (semánticamente cercanos) | Filtrados por `required_keyword` |
| Cobertura | Alta relevancia, baja exhaustividad | Baja relevancia, alta exhaustividad |

La elección entre modos la toma el orquestador al analizar el intent de la pregunta.

---

## Arquitectura

### Patrón: Hexagonal (Ports & Adapters)

```
Usuario
  └→ FastAPI / Lambda           (adapter primario)
       └→ QueryUseCase          (application layer)
            └→ LangGraph Graph
                 ├→ orchestrator_node      — Gemini 2.5 Pro
                 ├→ book_agent_1..7        — Gemini 2.5 Flash (paralelo)
                 ├→ pattern_generator      — Gemini 2.5 Pro (solo modo exhaustivo)
                 ├→ list_extractor_1..7    — Gemini 2.5 Flash (solo modo exhaustivo)
                 └→ consolidator_node      — Gemini 2.5 Pro
```

### Regla de dependencias

- `domain/` — no depende de nada externo (modelos + puertos abstractos)
- `agents/` y `application/` — solo dependen de `domain/ports.py`
- `adapters/` — implementan los puertos con tecnologías concretas
- `main.py` — único lugar donde se cablean las dependencias (composition root)

### Flujo de una query (modo normal)

```
POST /query {"query": "..."}
  │
  ▼
FastAPI → QueryUseCase.handle()
  │
  ▼
LangGraph.invoke(state)
  │
  ├─ [orchestrator_node]
  │    Lee knowledge_base/*.txt → Gemini 2.5 Pro
  │    Decide: qué libros activar + sub-queries RAG + si necesita modo exhaustivo
  │
  ├─ Send("book_agent_N", state) × N libros relevantes   ← paralelo
  │    Cada uno: Pinecone.search(top-k, filter: book_id) → Gemini 2.5 Flash
  │    → respuesta narrativa parcial por libro
  │
  └─ [consolidator_node]
       Gemini 2.5 Pro sintetiza todas las respuestas → respuesta final con citas
```

### Flujo en modo exhaustivo (queries de completitud)

Activado cuando la query pide enumeración completa: "all spells", "most used", "every horcrux", etc.

```
[orchestrator_node]
  exhaustive: true, required_keyword: "hermione"
  │
  ├─ Send("book_agent_N", state) × N     ← paralelo (respuesta narrativa normal)
  │
  └─ Send("pattern_generator", state)    ← único
       │
       │  LLM genera patrones de escritura de J.K. Rowling por libro
       │  Ej: "Hermione said", "Hermione whispered", "said Hermione"
       │
       └─ Send("list_extractor_N", state) × N   ← paralelo
            Pinecone keyword_search(patrones AND required_keyword)
            LLM produce bullet list de ocurrencias individuales
            │
            ▼
       [consolidator_node]
         Recibe: respuestas narrativas + listas de ocurrencias
         Cuenta frecuencia, declara ganador, sintetiza respuesta final
```

---

## Estructura de archivos

```
horrocruxes/
├── domain/
│   ├── models.py              # BookContext, RetrievedChunk, BookAgentOutput,
│   │                          # ExhaustiveListOutput, QueryResult
│   └── ports.py               # LLMPort, VectorStorePort, ContextStorePort,
│                              # BookLoaderPort, QueryHandlerPort
│
├── application/
│   └── query_use_case.py      # Implementa QueryHandlerPort, ejecuta el grafo
│
├── agents/
│   ├── state.py               # HorrocruxesState (TypedDict + operator.add)
│   ├── graph.py               # Construcción del grafo LangGraph con fan-out condicional
│   ├── orchestrator_node.py   # Routing + decisión de modo exhaustivo
│   ├── book_agent_node.py     # Búsqueda semántica top-k → respuesta narrativa
│   ├── pattern_generator_node.py  # Genera patrones de escritura de Rowling (exhaustivo)
│   ├── list_extractor_node.py     # Keyword scan AND → bullet list (exhaustivo)
│   └── consolidator_node.py   # Sintetiza + cuenta frecuencias → respuesta final
│
├── adapters/
│   ├── llm/
│   │   ├── gemini_llm.py      # GeminiLLMAdapter → LLMPort
│   │   └── anthropic_llm.py   # AnthropicLLMAdapter → LLMPort (alternativa)
│   ├── rag/
│   │   ├── pinecone_rag.py    # PineconeRAGAdapter → VectorStorePort
│   │   │                      # search(): semántico top-k con filtro book_id
│   │   │                      # keyword_search(): AND logic (required + patterns)
│   │   └── chroma_rag.py      # ChromaRAGAdapter → VectorStorePort (local/dev)
│   ├── storage/
│   │   └── s3_book_loader.py  # S3BookLoaderAdapter → BookLoaderPort
│   ├── context/
│   │   └── file_context.py    # FileContextAdapter → ContextStorePort
│   └── api/
│       ├── fastapi_app.py     # FastAPI app factory
│       └── lambda_handler.py  # Mangum wrapper para AWS Lambda
│
├── knowledge_base/            # 14 .txt (7 libros × characters + summary)
│                              # Usados por el orchestrator para routing ligero
├── scripts/
│   ├── ingest_books.py        # S3 → chunks → Pinecone (one-time)
│   ├── run_tests.py           # 5 test cases del hackathon (con --debug)
│   └── app.py                 # Streamlit UI
│
├── tests/
│   └── test_api.py            # Smoke tests con stubs (sin API keys)
│
├── config.py                  # Modelos, índices, chunking, paths
├── main.py                    # Composition root: cablea adapters + uvicorn
└── requirements.txt
```

---

## Stack tecnológico

| Componente | Tecnología |
|---|---|
| Orquestación multi-agente | LangGraph (`Send` API para fan-out paralelo) |
| LLM — Orquestador / Consolidador / Pattern Generator | Gemini 2.5 Pro |
| LLM — Book Agents / List Extractors | Gemini 2.5 Flash |
| Vector store | Pinecone (integrated embedding: llama-text-embed-v2) |
| Búsqueda semántica | Pinecone `index.search()` con filtro `book_id` |
| Búsqueda exhaustiva | Pinecone `index.search()` top-k=500 + filtro AND en memoria |
| Fuente de libros | AWS S3 (`s3://harry-potter-books-epam/Book1.txt` ... `Book7.txt`) |
| Routing ligero | 14 archivos `.txt` en `knowledge_base/` |
| API | FastAPI + Uvicorn |
| Lambda | Mangum (ASGI → Lambda handler) |
| SDK Gemini | `google-genai` ≥ 1.0.0 |

---

## Modos de búsqueda

### Modo normal (top-k semántico)

El orchestrator genera 2–4 sub-queries semánticas. Cada book agent hace `search(top_k=6)` por query, deduplica y entrega los chunks más relevantes al LLM.

**Cuándo:** queries narrativas o de análisis (comparaciones, descripciones, eventos específicos).

### Modo exhaustivo (keyword scan + pattern matching)

Activado automáticamente por el orchestrator cuando detecta señales de completitud: "all", "every", "most used", "most often", "how many total", etc.

El flujo adicional:
1. **Pattern Generator** usa el LLM para generar frases de escritura de Rowling por libro (ej: `"Hermione said"`, `"Hermione whispered"`, `"said Hermione"`).
2. **List Extractors** (uno por libro) hacen `keyword_search()` con lógica AND: chunk debe contener `required_keyword` AND al menos uno de los patrones.
3. El **Consolidator** recibe las listas de ocurrencias individuales y cuenta frecuencias.

**Cuándo:** queries que requieren enumeración completa donde omitir un ítem daría una respuesta incorrecta.

---

## Variables de entorno

Crear un archivo `.env` en la raíz del proyecto:

```env
# LLM
GOOGLE_API_KEY=...

# Vector store
PINECONE_API_KEY=...

# Almacenamiento (solo para ingesta)
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
AWS_DEFAULT_REGION=us-east-1
S3_BUCKET=harry-potter-books-epam

# Modelos (opcionales — tienen defaults en config.py)
BOOK_AGENT_MODEL=gemini-2.5-flash-preview-04-17
ORCHESTRATOR_MODEL=gemini-2.5-pro-preview-03-25
```

---

## Instalación y uso local

```bash
# 1. Instalar dependencias
pip install -r requirements.txt

# 2. Configurar variables de entorno
cp .env.example .env
# Editar .env con tus keys

# 3. Levantar servidor
python3 main.py
# → http://localhost:8000

# 4. Verificar
curl http://localhost:8000/health

# 5. Query de prueba
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"query": "What did Harry use to sneak around Hogwarts at night?"}'
```

### Streamlit UI

```bash
STREAMLIT_BROWSER_GATHER_USAGE_STATS=false \
streamlit run scripts/app.py --server.port 8501 --server.headless true
```

---

## API

### `GET /health`

```json
{"status": "ok", "service": "horrocruxes"}
```

### `POST /query`

**Request:**
```json
{"query": "What are all of Voldemort's Horcruxes?"}
```

**Response:**
```json
{
  "query": "What are all of Voldemort's Horcruxes?",
  "answer": "Voldemort created seven Horcruxes...",
  "books_consulted": [2, 6, 7],
  "citations": ["HBP Ch. HORCRUXES", "DH Ch. THE BATTLE OF HOGWARTS"],
  "partial_answers": [
    {
      "book_id": 6,
      "book_title": "Harry Potter and the Half-Blood Prince",
      "short": "HBP",
      "answer": "In this book, Dumbledore reveals...",
      "citations": ["HBP Ch. HORCRUXES"]
    }
  ]
}
```

---

## Despliegue en AWS Lambda

### Handler

```
adapters.api.lambda_handler.handler
```

El `lambda_handler.py` usa **Mangum** para adaptar la app FastAPI al formato de AWS Lambda + API Gateway.

### Consideraciones

| Aspecto | Detalle |
|---|---|
| Runtime | Python 3.10+ |
| Timeout | Configurar en **5 minutos** mínimo (modo exhaustivo puede tardar más) |
| Memory | 512 MB recomendado |
| Variables de entorno | `GOOGLE_API_KEY`, `PINECONE_API_KEY` (no incluir en el package) |
| Archivos incluidos | Todo el proyecto + `knowledge_base/` (requerido por `FileContextAdapter`) |
| Dependencias excluidas | `boto3` ya viene en el runtime de Lambda |

### Package de despliegue

```bash
# Instalar dependencias en carpeta local
pip install -r requirements.txt --target ./package

# Copiar código fuente
cp -r adapters agents application domain knowledge_base config.py main.py ./package/

# Crear ZIP
cd package && zip -r ../horrocruxes.zip . && cd ..
```

### Variables de entorno en Lambda

Configurar en la consola de AWS Lambda o via SAM/CDK:

```
GOOGLE_API_KEY         = <tu key>
PINECONE_API_KEY       = <tu key>
BOOK_AGENT_MODEL       = gemini-2.5-flash-preview-04-17
ORCHESTRATOR_MODEL     = gemini-2.5-pro-preview-03-25
```

### SAM template mínimo

```yaml
AWSTemplateFormatVersion: '2010-09-09'
Transform: AWS::Serverless-2016-10-31

Resources:
  HorrocruxesFunction:
    Type: AWS::Serverless::Function
    Properties:
      Handler: adapters.api.lambda_handler.handler
      Runtime: python3.11
      Timeout: 300
      MemorySize: 512
      Environment:
        Variables:
          GOOGLE_API_KEY: !Ref GoogleApiKey
          PINECONE_API_KEY: !Ref PineconeApiKey
          BOOK_AGENT_MODEL: gemini-2.5-flash-preview-04-17
          ORCHESTRATOR_MODEL: gemini-2.5-pro-preview-03-25
      Events:
        Api:
          Type: Api
          Properties:
            Path: /{proxy+}
            Method: any
```

---

## Scripts de utilidad

### Indexar libros en Pinecone

```bash
# Indexar un libro específico (1–7)
python3 scripts/ingest_books.py --book-id 3

# Re-indexar todos (borrar namespace primero)
python3 -c "
import os; from dotenv import load_dotenv; load_dotenv()
from pinecone import Pinecone
from config import PINECONE_INDEX, PINECONE_NAMESPACE
pc = Pinecone(api_key=os.environ['PINECONE_API_KEY'])
pc.Index(PINECONE_INDEX).delete(delete_all=True, namespace=PINECONE_NAMESPACE)
print('Namespace borrado.')
"
for i in 1 2 3 4 5 6 7; do python3 scripts/ingest_books.py --book-id $i; done
```

### Correr los tests del hackathon

```bash
# Correr test N (1–5)
python3 scripts/run_tests.py N

# Con debug — muestra JSON del orchestrator y chunks recuperados
python3 scripts/run_tests.py N --debug
```

### Smoke tests (sin API keys)

```bash
pytest tests/test_api.py -v
```

---

## Resultados de los tests

| # | Pregunta | Estado |
|---|----------|--------|
| 1 | Invisibility Cloak + Marauder's Map | ✅ |
| 2 | All of Voldemort's Horcruxes | ✅ Los 7 con discovery + destruction |
| 3 | Snape vs Draco evolution | ✅ Análisis profundo multi-libro |
| 4 | Hermione's spells in PoA + most used | ✅ Modo exhaustivo con Pattern Generator |
| 5 | Everything about Hogwarts | ✅ Fundadores, casas, lugares secretos, eventos |

---

## Configuración de Pinecone

- **Index:** `harry-potter-books`
- **Namespace:** `hp-books`
- **Embedding model:** `llama-text-embed-v2` (NVIDIA, integrated)
- **Dimensions:** 768
- **Metric:** cosine
- **Chunk size:** 800 caracteres / 100 overlap
- **Filtro por libro:** metadata `book_id` (int 1–7)
- **Total chunks indexados:** ~10,567 (7 libros)
