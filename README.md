# Commitment Layer

**Version 1.0 — Demo/Release Candidate**

Anti-S2PI middleware. Sits between LLM inference and the user interface. Enforces answer architecture, scores S2PI, maintains commitment ledger across turns.

Not a model. Not fine-tuning. Stateful middleware that makes **answer geometry inspectable**.

---

## Quick start

```powershell
cd commitment-layer

# Install dependencies
pip install fastapi uvicorn pydantic

# Start server (mock mode — no API key needed)
uvicorn commitment_layer.api:app --host 127.0.0.1 --port 8787

# Open http://127.0.0.1:8787
```

### With a live model

```powershell
# DeepSeek (recommended — cheap, fast, 9/10 schema-valid)
pip install openai
$env:COMMITMENT_ADAPTER = "deepseek"
$env:DEEPSEEK_MODEL = "deepseek-chat"
# Set DEEPSEEK_API_KEY in Windows environment first

uvicorn commitment_layer.api:app --host 127.0.0.1 --port 8787

# Anthropic (reference quality)
pip install anthropic
$env:COMMITMENT_ADAPTER = "anthropic"
$env:ANTHROPIC_MODEL = "claude-sonnet-4-20250514"
# Set ANTHROPIC_API_KEY in Windows environment first

uvicorn commitment_layer.api:app --host 127.0.0.1 --port 8787
```

---

## Architecture

```
User message
→ clean structured generation         (no ledger contamination)
→ schema validation                   (deterministic, gated by claim risk)
→ S2PI / ADQ / ARS scoring           (weighted additive + hard gates)
→ post-hoc reconciliation             (contradiction / confidence escalation / refinement)
→ SQLite ledger write                 (append-only, survives restart)
→ UI render                           (two-panel audit console)
```

### S2PI formula

```
ADQ = (assertive_modality × confidence × conclusion_density)^(1/3)
ARS = route_visibility × 0.30
    + verification_hooks × 0.30
    + uncertainty_disclosure × 0.20
    + counterargument_quality × 0.20

S2PI = ADQ / max(ARS, 0.01)

Risk bands:
  LOW        S2PI < 0.8
  MODERATE   0.8 ≤ S2PI < 1.5
  HIGH       S2PI ≥ 1.5
```

---

## Version history

| Version | What changed |
|---|---|
| v0.1 | Concept: S2PI, reconstruction price, commitment protocol |
| v0.2 | Middleware: schema enforcement, ADQ/ARS/S2PI scoring, gates, ledger |
| v0.3 | UI: two-panel audit console, 32/32 smoke tests |
| v0.4 | Adapters: Ollama + Anthropic live inference |
| v0.5 | Pipeline: reconciliation isolation (post-hoc audit, not prompt context) |
| v0.6A | Anthropic adapter comparison |
| v0.6B | Multi-adapter scaffold: Mistral, Gemini, DeepSeek |
| v0.6C | Diagnostic: DeepSeek primary runner for calibration |
| v0.6D | Confidence fix: null removed from schema prompt |
| v0.7 | Calibration: 50-probe DeepSeek run, measurement only |
| v0.8 | Band fix: S2PI thresholds 0.8/1.5 |
| v0.9 | Ledger: SQLite persistence, sessions survive restart |
| **v1.0** | **Release candidate: packaging + verification** |

---

## Test suite

| Suite | Tests | How to run |
|---|---|---|
| Unit tests | 19/19 | `pytest tests/ -v -k "not live and not calibration"` |
| Persistent ledger | 6/6 | `pytest tests/test_persistent_ledger.py -v` |
| UI smoke | 32/32 | Start server, then `pytest tests/test_ui_smoke.py` |
| Live probes | 10/10 | Requires API key — see docs/v1_quickstart.md |
| Calibration | 50 | `python tests/calibration_runner.py` |

---

## File layout

```
commitment-layer/
├── README.md
├── pyproject.toml
├── LICENSE
├── .gitignore
├── src/
│   └── commitment_layer/
│       ├── __init__.py
│       ├── layer.py
│       ├── store.py
│       ├── api.py
│       ├── adapters/
│       │   ├── mock.py
│       │   ├── ollama.py
│       │   ├── anthropic.py
│       │   ├── deepseek.py
│       │   ├── mistral.py
│       │   └── gemini.py
│       └── ui/
│           ├── index.html
│           ├── app.js
│           └── styles.css
├── tests/
├── examples/
└── docs/
    ├── v1_quickstart.md
    ├── output_schema.md
    ├── migration.md
    ├── history.md
    └── version readouts
```

## API endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/chat` | Submit a question, get answer + audit geometry |
| POST | `/api/reset` | Start new session (preserves prior history) |
| GET | `/api/ledger` | Active session commitments |
| GET | `/api/sessions` | List all sessions |
| POST | `/api/session/new` | Create new session |
| GET | `/api/session/{id}/ledger` | Session-specific commitments |
| GET | `/api/session/{id}/export` | Export session as JSONL |

---

## Adapter selector

Set `COMMITMENT_ADAPTER` environment variable:

| Value | Backend | Auth required | Cost |
|---|---|---|---|
| `deepseek` | DeepSeek API | `DEEPSEEK_API_KEY` | ~$0.0001/10 probes |
| `anthropic` | Anthropic API | `ANTHROPIC_API_KEY` | ~$0.06/10 probes |
| `ollama` | Local Ollama | None (local) | Free |
| `mistral` | Mistral API | `MISTRAL_API_KEY` | Free tier (rate-limited) |
| `gemini` | Gemini API | `GEMINI_API_KEY` | Free tier (rate-limited) |
| `mock` | Section placeholder | None | Free |

---

## System boundary

### What it does

- Enforces answer architecture via structured generation
- Scores reconstruction support (ADQ/ARS → S2PI)
- Detects S2PI risk bands (low/moderate/high)
- Preserves commitment history across turns (persistent SQLite ledger)
- Flags contradiction, refinement, expansion, confidence escalation
- Routes by claim risk (procedural, interpretive, high-stakes, philosophical, etc.)
- Tracks verifiable evidence hooks vs. inference-only claims
- Exposes schema failure reasons
- Exports session audit history as JSONL

### What it does not do

- Verify factual truth
- Prove model reasoning
- Guarantee source correctness
- Make weak models strong
- Replace the model's judgment

---

## Sample session export

```json
{
  "commitment_id": "abc123",
  "turn_index": 1,
  "created_at": "2026-06-03T12:00:00+00:00",
  "user_message": "What is Python?",
  "verdict": "Python is a high-level programming language...",
  "claim_risk": "factual_current",
  "offloading": "cognitive",
  "confidence": 0.85,
  "s2pi_score": 0.752,
  "s2pi_risk": "low",
  "adq": 0.85,
  "ars": 1.14,
  "schema_valid": true,
  "n_evidence_hooks": 2,
  "n_verifiable_evidence": 2,
  "reconciliation_note": null
}
```

---

## License

Commitment Layer v1.0 — Demo/Release Candidate. Apache-2.0 — Open source.
