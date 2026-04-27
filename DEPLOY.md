# Deploy — AWS Lambda

## Endpoint productivo

```
https://6ohlala5o7xwaslg6f2pwmy57y0vixjr.lambda-url.us-east-1.on.aws
```

| Recurso | Valor |
|---|---|
| Función | `horrocruxes` |
| Región | `us-east-1` |
| Runtime | `python3.11` |
| Timeout | 300s |
| Memory | 512 MB |
| Auth | `NONE` a nivel AWS — autenticación por `X-API-Key` en la app |

## Autenticación

Todas las rutas excepto `/health` requieren el header `X-API-Key`:

```bash
curl -X POST https://6ohlala5o7xwaslg6f2pwmy57y0vixjr.lambda-url.us-east-1.on.aws/query \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <API_KEY>" \
  -d '{"query": "What are all of Voldemort'\''s Horcruxes?"}'
```

Sin el header → `401 Unauthorized`. La key está configurada como variable de entorno `API_KEY` en la función Lambda.

---

## Requisitos

- AWS CLI configurado con el usuario `horrocrux-deploy`
- Python 3.10+ local (para el packaging)
- Dependencias de prod en `requirements.txt`

---

## Redeploy (actualizar código)

```bash
# 1. Instalar dependencias compiladas para Linux x86_64 / Python 3.11
pip install -r requirements.txt \
  -t .lambda-build/ \
  --platform manylinux2014_x86_64 \
  --only-binary=:all: \
  --python-version 3.11

# 2. Copiar código fuente
cp -r adapters application domain bootstrap.py config.py main.py knowledge_base .lambda-build/
# Nota: agents/ ya no existe — los agentes están en application/agents/

# 3. Crear ZIP
cd .lambda-build && zip -r ../horrocruxes.zip . && cd ..

# 4. Subir a Lambda
aws lambda update-function-code \
  --function-name horrocruxes \
  --zip-file fileb://horrocruxes.zip \
  --region us-east-1

# 5. Limpiar artefactos locales
rm -rf .lambda-build horrocruxes.zip
```

---

## Variables de entorno en Lambda

Están configuradas directamente en la función. Para actualizarlas:

```bash
aws lambda update-function-configuration \
  --function-name horrocruxes \
  --region us-east-1 \
  --environment "Variables={
    GEMINI_API_KEY=...,
    PINECONE_API_KEY=...,
    API_KEY=...,
    BOOK_AGENT_MODEL=gemini-2.5-flash,
    ORCHESTRATOR_MODEL=gemini-2.5-pro,
    S3_BUCKET=harry-potter-books-epam,
    PINECONE_INDEX=harry-potter-books,
    PINECONE_NAMESPACE=hp-books
  }"
```

---

## Arquitectura del deploy

```
HTTP Request
    │
    ▼
AWS Lambda Function URL  (auth: NONE)
    │
    ▼
adapters/api/lambda_handler.py  ← Mangum traduce evento → ASGI
    │
    ▼
adapters/api/fastapi_app.py     ← FastAPI maneja routing/validación + auth X-API-Key
    │
    ▼
application/query_use_case.py   ← Lógica de negocio (GraphPort)
    │
    ▼
application/agents/graph.py     ← LangGraph orquesta los nodos
    ├─ orchestrator_node.py     ← Gemini 2.5 Pro: routing + modo
    ├─ book_agent_node.py       ← Gemini 2.5 Flash × 7: RAG semántico
    ├─ pattern_generator_node.py← Gemini 2.5 Pro: keywords exhaustivos
    ├─ list_extractor_node.py   ← Gemini 2.5 Flash × 7: RAG exhaustivo
    └─ consolidator_node.py     ← Gemini 2.5 Pro: síntesis final
```

---

## Notas importantes

- `uvicorn` **no** va en `requirements.txt` — Lambda usa Mangum, no uvicorn.
  `uvicorn` se importa solo en `if __name__ == "__main__":` para dev local.
- El packaging usa `--only-binary=:all:` para obtener wheels Linux precompilados.
  Sin esto, las extensiones nativas (grpc, protobuf) fallarían en Lambda.
- El ZIP descomprimido pesa ~148 MB (límite Lambda: 250 MB).
- Para dev local: `pip install -r requirements-dev.txt` (incluye uvicorn, streamlit, etc.)
