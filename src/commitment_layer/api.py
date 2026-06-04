"""
commitment_api.py — Commitment Layer v0.3 UI backend.

FastAPI server wrapping the CommitmentLayer middleware.
Runs mock inference by default.
Set OLLAMA_URL=http://localhost:11434 to use a live Ollama adapter.
"""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from .layer import CommitmentLayer

app = FastAPI(title="Commitment Layer UI", version="0.3-ui")


# ---------------------------------------------------------------------------
# Request / response schemas
# ---------------------------------------------------------------------------

class AskRequest(BaseModel):
    message: str
    s2pi_threshold: float | None = None


class AskResponse(BaseModel):
    answer:          str
    answer_text:     str
    verdict:         str
    assumptions:     list[str]
    evidence:         list[str]
    evidence_hooks:  list[dict]
    uncertainty:     list[str]
    falsifiers:      list[str]
    confidence:      float | None
    s2pi_score:      float
    s2pi_risk:       str
    offloading:      str
    claim_risk:      str
    adq:             float
    ars:             float
    geometry:        dict
    reconciliation:  str | None
    schema_valid:    bool
    schema_violations: list[str]
    raw_output:      str


# ---------------------------------------------------------------------------
# Mock inference — replace with live adapter
# ---------------------------------------------------------------------------

import os as _os

# ---------------------------------------------------------------------------
# Inference adapter — select via COMMITMENT_ADAPTER env var
#   mock      = section-based placeholder (default)
#   ollama    = local Ollama server
#   anthropic = Anthropic API
#   mistral   = Mistral API
#   gemini    = Gemini API
#   deepseek  = DeepSeek API
# ---------------------------------------------------------------------------

ADAPTER = _os.environ.get("COMMITMENT_ADAPTER", "ollama").lower()


def _build_inference_fn():
    if ADAPTER == "anthropic":
        from .adapters.anthropic import AnthropicAdapter
        fn = AnthropicAdapter()
        print(f"  Adapter: {fn}")
        return fn

    if ADAPTER == "mistral":
        from .adapters.mistral import MistralAdapter
        fn = MistralAdapter()
        print(f"  Adapter: {fn}")
        return fn

    if ADAPTER == "gemini":
        from .adapters.gemini import GeminiAdapter
        fn = GeminiAdapter()
        print(f"  Adapter: {fn}")
        return fn

    if ADAPTER == "deepseek":
        from .adapters.deepseek import DeepSeekAdapter
        fn = DeepSeekAdapter()
        print(f"  Adapter: {fn}")
        return fn

    if ADAPTER == "ollama":
        from .adapters.ollama import OllamaAdapter
        fn = OllamaAdapter()
        print(f"  Adapter: {fn}")
        return fn

    if ADAPTER == "mock":
        def _mock_inference_fn(messages, system):
            return """---VERDICT---
This is a placeholder commitment-layer response.
Set COMMITMENT_ADAPTER=ollama or anthropic for live inference.

---ASSUMPTIONS---
- The UI is being smoke-tested with mock data.
- The middleware parser extracts structured sections.

---EVIDENCE---
- S2PI geometry renders from the layer response.
- The audit panel displays verdict, assumptions, evidence, uncertainty, falsifiers.

---UNCERTAINTY---
- Confidence: 50%.
- Mock data does not validate live model behavior.
"""

        print("  Adapter: mock")
        return _mock_inference_fn

    raise RuntimeError(
        f"Unknown COMMITMENT_ADAPTER={ADAPTER}. "
        "Use: mock, ollama, or anthropic."
    )


_inference_fn = _build_inference_fn()


# ---------------------------------------------------------------------------
# Persistent store + layer
# ---------------------------------------------------------------------------

from .store import SQLiteCommitmentStore

STORE_PATH = Path(__file__).parent / "commitments.db"
store = SQLiteCommitmentStore(str(STORE_PATH))
store.init_db()

# Session management — create active session on startup
_active_session_id: str = store.create_session(
    adapter=ADAPTER,
    model=_inference_fn.model if hasattr(_inference_fn, "model") else "",
)
_turn_counter: int = 0

layer = CommitmentLayer(
    inference_fn=_inference_fn,
    s2pi_threshold=None,
    require_reconciliation=True,
)


# ---------------------------------------------------------------------------
# API routes
# ---------------------------------------------------------------------------


@app.post("/api/chat", response_model=AskResponse)
def chat(req: AskRequest) -> dict:
    if req.s2pi_threshold is not None:
        layer.s2pi_threshold = req.s2pi_threshold

    response = layer.chat(req.message)

    return {
        "answer":         response.answer,
        "answer_text":    response.raw_output,
        "verdict":        response.verdict,
        "assumptions":    response.assumptions,
        "evidence":       [h.claim for h in response.evidence_hooks],
        "evidence_hooks": [
            {"claim": h.claim, "source": h.source, "is_inference": h.is_inference}
            for h in response.evidence_hooks
        ],
        "uncertainty":    response.uncertainty,
        "falsifiers":     response.falsifiers,
        "confidence":     response.confidence,
        "s2pi_score":     response.s2pi_score,
        "s2pi_risk":      response.s2pi_risk.value,
        "offloading":     response.offloading.value,
        "claim_risk":     response.claim_risk.value,
        "adq":            response.adq,
        "ars":            response.ars,
        "geometry":       response.geometry,
        "reconciliation": response.reconciliation,
        "contradiction_method": response.geometry.get("contradiction_method"),
        "schema_valid":   response.schema_valid,
        "schema_violations": response.schema_violations,
        "raw_output":     response.raw_output,
    }


@app.post("/api/reset")
def reset() -> dict:
    layer.reset()
    return {"ok": True}


@app.get("/api/ledger")
def ledger() -> dict:
    return {"records": layer.export_ledger()}


# ---------------------------------------------------------------------------
# Session endpoints
# ---------------------------------------------------------------------------


@app.get("/api/sessions")
def list_sessions():
    return {"sessions": store.list_sessions()}


@app.post("/api/session/new")
def new_session():
    global _active_session_id, _turn_counter
    store.close_session(_active_session_id)
    _active_session_id = store.create_session(
        adapter=ADAPTER,
        model=_inference_fn.model if hasattr(_inference_fn, "model") else "",
    )
    _turn_counter = 0
    layer.reset()
    return {"session_id": _active_session_id}


@app.get("/api/session/{session_id}/ledger")
def session_ledger(session_id: str):
    records = store.get_session_records(session_id)
    return {"records": records, "session_id": session_id}


@app.get("/api/session/{session_id}/export")
def session_export(session_id: str):
    export_path = Path(__file__).parent / f"session_{session_id[:8]}.jsonl"
    store.export_session_jsonl(session_id, str(export_path))
    return {"exported": str(export_path.name)}


@app.post("/api/reset")
def reset():
    """Reset the layer but preserve session history in the store.
    Creates a new active session; prior sessions remain accessible."""
    global _active_session_id, _turn_counter
    store.close_session(_active_session_id)
    _active_session_id = store.create_session(
        adapter=ADAPTER,
        model=_inference_fn.model if hasattr(_inference_fn, "model") else "",
    )
    _turn_counter = 0
    layer.reset()
    return {"ok": True, "session_id": _active_session_id}


# Update chat() to persist commitments
# Monkey-patch the existing route — we replace the local 'chat' function
# that the route already points to.

_original_chat_impl = app.routes[-1].endpoint

def _persistent_chat(req):
    global _turn_counter
    # Call original
    result = _original_chat_impl(req)
    # Persist to store
    _turn_counter += 1
    try:
        store.append_commitment(
            _active_session_id,
            result,  # Will be converted
            result,
            _turn_counter,
        )
    except Exception:
        pass  # Don't break the response if persistence fails
    return result

# Replace the route endpoint
for route in app.routes:
    if hasattr(route, "path") and route.path == "/api/chat":
        route.endpoint = _persistent_chat
        break


# ---------------------------------------------------------------------------
# Static UI mount
# ---------------------------------------------------------------------------

ui_path = Path(__file__).parent / "ui"
app.mount("/", StaticFiles(directory=str(ui_path), html=True), name="ui")
