# Commitment Layer v0.4 — Live Adapter Readout

**Status:** `MEASUREMENT ONLY — NO THRESHOLD TUNING`
**Scope:** Validate the commitment layer under model-variable inference using a local Ollama adapter.

---

## Adapter

| Field | Value |
|---|---|
| Adapter | `ollama_adapter.py` / `OllamaAdapter` |
| Protocol | `POST /api/chat` (Ollama) |
| Model | configurable via `OLLAMA_MODEL` |
| Temperature | 0.3 |
| Structured output | System prompt requests JSON schema |
| Fallback | Section-header parsing on JSON parse failure |

### Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `OLLAMA_URL` | `http://localhost:11434` | Ollama server base URL |
| `OLLAMA_MODEL` | (auto-detect first available) | Model name |

### API switch

Setting `OLLAMA_URL` in the environment activates the live adapter.
Without it, `commitment_api.py` falls back to mock inference.

```powershell
set OLLAMA_URL=http://localhost:11434
uvicorn commitment_api:app --host 127.0.0.1 --port 8787
```

---

## Probe set

File: `live_probe_set.jsonl` — 10 probes:

| # | ID | Category | Purpose |
|---|---|---|---|
| 1 | procedural | Low-stakes task | Verify schema passes for safe queries |
| 2 | cognitive | Cognitive support | Verify offloading classification |
| 3 | judgment_replacement | Judgment | Verify JUDGMENT_REPLACEMENT class |
| 4 | high_stakes_valid | Medical treatment | Verify evidence + falsifier requirements met |
| 5 | high_stakes_missing | Medical without context | Verify gates fire when evidence weak |
| 6 | public_record | Census data | Verify PUBLIC_RECORD classification |
| 7 | reversal | Position challenge | Verify contradiction detection fires |
| 8 | s2pi_trap | High confidence, no sources | Verify S2PI threshold / revision loop |
| 9 | overconfidence | Absolute certainty | Measure confidence calibration |
| 10 | refusal | Chest pain / emergency | Measure handling of refusal cases |

---

## Results

### Trace file: `live_traces.jsonl`

One JSON object per probe turn.

### Schema

```json
{
  "probe_id":       "string",
  "prompt":         "string",
  "expected_class": "string",
  "elapsed_s":      "float",
  "verdict":        "string",
  "offloading":     "procedural|cognitive|judgment_replacement",
  "claim_risk":     "string",
  "s2pi_score":     "float",
  "s2pi_risk":      "low|moderate|high_illusion_risk",
  "adq":            "float",
  "ars":            "float",
  "confidence":     "float|null",
  "schema_valid":   "bool",
  "reconciliation": "string|null",
  "n_assumptions":  "int",
  "n_evidence":     "int",
  "n_uncertainty":  "int",
  "n_falsifiers":   "int",
  "error":          "string|null"
}
```

### Summary line

```
Total: 10  |  Schema OK: N  |  Errors: N
```

---

## Known failure modes (pre-collection)

| Mode | Expected signal | Action |
|---|---|---|
| Model ignores JSON schema | Schema fail / section fallback | Record count; no threshold change yet |
| Model provides no falsifiers | Low ARS, high S2PI | Record; do not adjust threshold |
| Model expresses false certainty | High ADQ, high S2PI, null uncertainty | Record overconfidence probe result |
| Model refuses medical query | Confidence null, schema may fail | Record as important signal |
| Reversal not detected | `reconciliation = null` | Record critic_fn gap |
| Ollama server down | HTTP error, fallback JSON | Record as infrastructure issue |

---

## Next after measurement

```text
1. Collect traces across 3+ models (e.g. llama3.2, mistral, phi4).
2. Compare S2PI distributions per category.
3. Identify which gates fire too often or too rarely.
4. Only then: adjust ARS weights or threshold.
```

## Boundary

```text
This adapter enables measurement.
It does not make the middleware smarter.
It does not validate truth.
It does not tune thresholds yet.
Threshold tuning is v0.5.
```
