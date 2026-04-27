"""
Composition root — the only place that wires concrete adapters to ports.
Everything else depends on abstractions (ports), never on this file.
"""
import os
from dotenv import load_dotenv

load_dotenv()

from adapters.api.fastapi_app import create_app
from bootstrap import create_query_handler

# ── Dependency injection ──────────────────────────────────────────────────────

query_handler = create_query_handler()

# ── FastAPI app (also imported by lambda_handler.py) ─────────────────────────

app = create_app(query_handler)

# ── Local dev entry-point ─────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=int(os.environ.get("PORT", 8000)), reload=True)
