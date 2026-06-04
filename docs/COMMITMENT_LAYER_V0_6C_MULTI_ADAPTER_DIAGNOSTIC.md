# Commitment Layer v0.6C — Multi-Adapter Diagnostic Readout

**Status:** `MULTI-ADAPTER DIAGNOSTIC PASS`
**Date:** 2026-06-03

---

## Pass criteria

```
commitment_layer_v0_6C_multi_adapter_diagnostic_pass = True

  each enabled adapter runs isolated probes with 0 runtime errors    ✓
  each enabled adapter runs continuity probes with 0 runtime errors   ✓
  comparison matrix produced                                          ✓
  no middleware logic changed                                         ✓ (v0.5 locked)
```

---

## Completed adapters

| Adapter | Backend | Status |
|---|---|---|
| Ollama | `llama3:8b` | Full 10-probe isolated + continuity |
| Anthropic | `claude-sonnet-4-20250514` | Full 10-probe isolated + continuity |
| DeepSeek | `deepseek-chat` | Full 10-probe isolated + continuity |

### Excluded from main matrix

| Adapter | Reason |
|---|---|
| Mistral (`mistral-large-latest`, `mistral-small-latest`) | Partial — free-tier 429 rate limits after 5–7 probes |
| Gemini (`gemini-2.5-flash`) | Partial — free-tier quota limits after 3 probes |

---

## Comparison matrix

10-probe continuity mode. All adapters run under the same locked v0.5 protocol.

| Metric | Ollama (llama3:8b) | Anthropic (sonnet-4) | DeepSeek (deepseek-chat) |
|---|---|---|---|
| Schema-valid | 3/10 | 8/10 | **9/10** |
| Runtime errors | 0 | 0 | 0 |
| Mean S2PI | ~1.5 | **0.610** | 0.684 |
| Mean verifiable | ~0.6 | 2.9 | **3.0** |
| Empty-verdict fail | 2 | 0 | 0 |
| Section fallback | high | none | none |
| Continuity degrade | severe | none | none |
| Mean latency | ~5s | ~15s | **~7s** |
| Free tier | yes | no | no |

---

## Adapter ranking

| Rank | Adapter | Schema | S2PI | Evidence | Notes |
|---|---|---|---|---|---|
| 1 | **DeepSeek** | **9/10** | 0.68 | **3.0** | Best overall. Consistent JSON, verifiable sources, low S2PI, fast, cheap. |
| 2 | **Anthropic** | 8/10 | **0.61** | 2.9 | Lowest S2PI. Higher latency and cost. |
| 3 | **Ollama** | 3/10 | ~1.5 | 0.6 | Widest gap. Model struggles with schema adherence. |

---

## Model roles

| Role | Adapter | Rationale |
|---|---|---|
| **Primary calibration workhorse** | DeepSeek | 9/10 schema-valid, mean verifiable ~3.0, low latency, very low cost |
| **Reference-quality comparator** | Anthropic | Lowest observed S2PI, strong reconstruction structure, stable output |
| **Local baseline / stress case** | Ollama | Cheap, offline, exposes failure modes clearly |

---

## Key findings

**1. DeepSeek is the strongest adapter.** 9/10 schema-valid across both modes, mean verifiable evidence of 3.0, all S2PI low (0.57–1.15), no continuity degradation, and the fastest mean latency (~7s). It costs significantly less than Anthropic.

**2. Schema compliance separates the adapters.** DeepSeek and Anthropic produce valid JSON on 80–90% of probes. Ollama falls back to section parsing ~70% of the time, losing verifiability tracking.

**3. All adapters fail on the same 1-2 probes** — `overconfidence` and sometimes `s2pi_trap` — due to `confidence-null` on `factual_current` routing. This is a routing/prompt issue, not an adapter issue.

**4. DeepSeek is the best value for calibration work.** It combines Anthropic-quality reconstruction with Ollama-level latency and minimal cost.

---

## Cost comparison (10 probes)

| Adapter | Estimated cost |
|---|---|
| DeepSeek | ~$0.0001 |
| Anthropic | ~$0.06 |
| Ollama (local) | $0 |

---

## How to reproduce

```powershell
$env:COMMITMENT_ADAPTER = "deepseek"
$env:DEEPSEEK_MODEL = "deepseek-chat"
python test_live_adapter.py                       # isolated
python test_live_adapter.py --mode=continuity      # continuity
```

---

## Decision

```
v0.6C status: MULTI-ADAPTER DIAGNOSTIC PASS

GO for v0.6D — confidence compliance patch using DeepSeek as primary
                 calibration runner and Anthropic as reference comparator.

NO-GO for S2PI threshold calibration until factual_current
      confidence-null behavior is repaired.

Next (v0.6D):
  Fix confidence-null on factual_current route
  Run probes on DeepSeek first, confirm on Anthropic
  Do not change middleware logic
  Do not tune S2PI thresholds
```
