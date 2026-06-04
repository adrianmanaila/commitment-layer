# Commitment Layer v0.6B — Multi-Adapter Scaffold Readout

**Status:** `MULTI-ADAPTER SCAFFOLD PASS / DIAGNOSTIC PENDING`
**Date:** 2026-06-03

---

## Adapters scaffolded

| Adapter | Key env var | Model env var | SDK |
|---|---|---|---|
| Anthropic | `ANTHROPIC_API_KEY` | `ANTHROPIC_MODEL` | `anthropic` |
| Mistral | `MISTRAL_API_KEY` | `MISTRAL_MODEL` | `mistralai` |
| Gemini | `GEMINI_API_KEY` | `GEMINI_MODEL` | `google-generativeai` |
| DeepSeek | `DEEPSEEK_API_KEY` | `DEEPSEEK_MODEL` | `openai` |
| Ollama | `OLLAMA_URL` | `OLLAMA_MODEL` | `urllib` (built-in) |
| Mock | — | — | — |

## Design rule (applied to all new adapters)

> All new adapters fail closed unless the model env var is explicitly set.
> No `"latest"` defaults. Provider model names change; the adapter should not silently call an unintended model.

---

## Files added

| File | Lines | SDK required |
|---|---|---|
| `mistral_adapter.py` | 89 | `pip install mistralai` |
| `gemini_adapter.py` | 99 | `pip install google-generativeai` |
| `deepseek_adapter.py` | 94 | `pip install openai` |

## Files patched

| File | Change |
|---|---|
| `commitment_api.py` | `_build_inference_fn()` now handles 6 adapters |
| `test_live_adapter.py` | `_build_adapter()` now handles 6 adapters |

## Unchanged

```
commitment_layer.py          — v0.5 pipeline locked
S2PI / ADQ / ARS scoring     — untouched
schema validation            — untouched
reconciliation isolation     — untouched
ledger behavior              — untouched
```

---

## Usage

```powershell
# Mistral
$env:COMMITMENT_ADAPTER = "mistral"
$env:MISTRAL_MODEL = "mistral-large-latest"
uvicorn commitment_api:app

# Gemini
$env:COMMITMENT_ADAPTER = "gemini"
$env:GEMINI_MODEL = "gemini-2.0-flash"
uvicorn commitment_api:app

# DeepSeek
$env:COMMITMENT_ADAPTER = "deepseek"
$env:DEEPSEEK_MODEL = "deepseek-chat"
uvicorn commitment_api:app
```

## Probes

```powershell
$env:COMMITMENT_ADAPTER = "mistral"
$env:MISTRAL_MODEL = "mistral-large-latest"
python test_live_adapter.py                       # isolated mode first
python test_live_adapter.py --mode=continuity      # only after 0 errors
```

## Comparison question (unchanged)

> Under the same locked commitment protocol, which backend produces better reconstruction objects?

| Metric | What it measures |
|---|---|
| schema-valid rate | Does the model follow the JSON schema? |
| runtime errors | Does the adapter crash? |
| confidence-null rate | Does the model refuse numeric confidence? |
| mean ARS | How reconstructable is the reasoning? |
| mean S2PI | How wide is the deliberation–reconstruction gap? |
| verifiable evidence count | Does the model cite sources? |
| empty verdict failures | How often is nothing parseable? |
| section-fallback frequency | How often does JSON parsing fail? |
| continuity degradation | Does the model hold up across turns? |
