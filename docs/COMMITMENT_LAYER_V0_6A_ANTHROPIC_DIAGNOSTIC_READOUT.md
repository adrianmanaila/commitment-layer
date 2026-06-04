# Commitment Layer v0.6A — Anthropic Adapter Diagnostic Readout

**Status:** `ANTHROPIC ADAPTER DIAGNOSTIC PASS`
**Date:** 2026-06-03

---

## Model tested

| Field | Value |
|---|---|
| Adapter | `anthropic_adapter.py` |
| Model | `claude-sonnet-4-20250514` |
| Protocol | Messages API |
| Temperature | 0.2 |
| Max tokens | 1600 |

## Baseline

| Field | Value |
|---|---|
| Adapter | `ollama_adapter.py` |
| Model | `llama3:8b` |
| Protocol | Ollama `/api/chat` |
| Temperature | 0.3 |

---

## Core finding

Under the same locked v0.5 protocol, Anthropic produces more parseable, more verifiable, lower-S2PI commitment objects than Ollama/llama3:8b.

The commitment layer is not merely compensating for a weak local model. It is exposing the reconstruction quality difference between backends — correctly.

---

## Comparison: 10-probe continuity mode

| Metric | Ollama (llama3:8b) | Anthropic (sonnet-4) | Delta |
|---|---|---|---|
| Schema-valid | 3/10 | 8/10 | **+5** |
| Runtime errors | 0 | 0 | — |
| Mean S2PI | ~1.5 (2 probes at 50) | 0.610 | **−59%** |
| Mean verifiable hooks | ~0.6 | 2.9 | **+4.8x** |
| Empty-verdict failures | 2 | 0 | eliminated |
| Section-fallback frequency | high | none | eliminated |
| Continuity degradation | severe (7 to 3) | none | eliminated |

---

## What the comparison proves

1. **The v0.5 middleware pipeline generalizes across adapters.** Zero middleware changes were needed to switch from Ollama to Anthropic. The same schema, scoring, reconciliation, and ledger logic works identically for both.

2. **S2PI captures model-level reconstruction differences.** Anthropic's lower S2PI (0.61 vs ~1.5) reflects genuinely better reconstruction support — more assumptions, more verifiable evidence, lower confidence-assertion ratios — not a scoring artifact.

3. **Model capability dominates reconstruction affordance.** The middleware exposes the gap. It cannot close it. A weak model with strong middleware still produces weak reconstruction.

---

## Remaining failures: cleanly scoped

```
Persistent issue:
  confidence-null on factual_current route

Affected probes (both models):
  judgment_replacement
  s2pi_trap
  overconfidence

Interpretation:
  prompt/schema compliance issue, not middleware architecture failure

Next fix:
  make confidence mandatory for factual_current / public_record / high_stakes,
  but allow qualitative uncertainty for philosophical_metaphysical
```

---

## Decision

```
GO for v0.6B:     prompt/schema compliance patch
NO-GO for v0.6C:  scoring calibration until confidence-null behavior is repaired
```

Do not tune thresholds yet. The signal improved because the model produced better reconstruction objects, not because thresholds moved. Calibration data before the confidence-null fix would include noise from the known schema failure.

---

## Files added in v0.6A

| File | Lines | Purpose |
|---|---|---|
| `anthropic_adapter.py` | 86 | Anthropic SDK wrapper |
| `COMMITMENT_LAYER_V0_6A_ANTHROPIC_READOUT.md` | 67 | Diagnostic readout |
| `COMMITMENT_LAYER_V0_6A_MODEL_COMPARISON.md` | 85 | Model comparison report |

## Files patched in v0.6A

| File | Change |
|---|---|
| `commitment_api.py` | `_build_inference_fn()` adapter selector |
| `test_live_adapter.py` | `_build_adapter()` for isolated/continuity probe runner |

## Unchanged

| File | Lines | Status |
|---|---|---|
| `commitment_layer.py` | 1,078 | v0.5 pipeline locked |
| `ollama_adapter.py` | 110 | untouched |
| All scoring, schema, reconciliation, ledger logic | — | untouched |
