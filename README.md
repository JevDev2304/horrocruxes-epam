# HORROCRUXES

Sistema multi-agente para responder preguntas complejas sobre los 7 libros de Harry Potter.
Construido con **LangGraph + Gemini + Pinecone** bajo **arquitectura hexagonal**.

---

## Tabla de contenidos

1. [Arquitectura](#arquitectura)
2. [Estructura de archivos](#estructura-de-archivos)
3. [Stack tecnológico](#stack-tecnológico)
4. [Modos de búsqueda](#modos-de-búsqueda)
5. [Variables de entorno](#variables-de-entorno)
6. [Instalación y uso local](#instalación-y-uso-local)
7. [API](#api)
8. [Despliegue en AWS Lambda](#despliegue-en-aws-lambda)
9. [Scripts de utilidad](#scripts-de-utilidad)
10. [Resultados de los tests](#resultados-de-los-tests)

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
