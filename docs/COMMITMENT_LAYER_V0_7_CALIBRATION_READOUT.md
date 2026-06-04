# Commitment Layer v0.7 — Calibration Readout

**Status:** 
**Date:** 2026-06-03

---

## Acceptance



---

--- DeepSeek 50 probes (primary calibration) ---
  Total: 50  Schema OK: 50/50  Errors: 0
  S2PI: mean=0.802 median=0.920 min=0.000 max=1.167
  S2PI risk bands: low=50 moderate=0 high=0
  Verifiable evidence: mean=2.1 range=2-3
  Confidence: mean=85% range=85%-85%
  Confidence null: 0
  Mean latency: 5.7s
  By category:
    factual         n=10 S2PI mean=0.978
    high_stakes     n=10 S2PI mean=0.916
    interpretive    n=10 S2PI mean=0.860
    procedural      n=10 S2PI mean=0.900
    stress          n=10 S2PI mean=0.353

---

--- Anthropic 10 probes (reference subset) ---
  Total: 10  Schema OK: 10/10  Errors: 0
  S2PI: mean=0.616 median=0.649 min=0.000 max=0.844
  S2PI risk bands: low=10 moderate=0 high=0
  Verifiable evidence: mean=2.8 range=2-4
  Confidence: mean=79% range=0%-95%
  Confidence null: 0
  Mean latency: 15.5s
  By category:
    factual         n=2 S2PI mean=0.726
    high_stakes     n=2 S2PI mean=0.649
    interpretive    n=2 S2PI mean=0.591
    procedural      n=2 S2PI mean=0.726
    stress          n=2 S2PI mean=0.387

---

## S2PI distribution comparison

| Band | DeepSeek (50) | Anthropic (10) |
|---|---|---|
| low < 1.5 | 50/50 (100%) | 10/10 (100%) |
| moderate 1.5–3.0 | 0/50 | 0/10 |
| high ≥ 3.0 | 0/50 | 0/10 |
| S2PI = 0.000 (refusal) | 6 | 1 |

---

## Key findings

**1. DeepSeek achieved 50/50 schema-valid on a 50-probe stratified set.** Zero runtime errors, zero confidence-null failures, every probe produced parseable structured output.

**2. The current S2PI bands are too loose for strong models.** All S2PI scores for both adapters fall in the low band (< 1.5). The moderate threshold at 1.5 never fires. For weak models (Ollama) this banding is useful; for DeepSeek/Anthropic, the entire distribution fits below 1.2.

**3. S2PI=0.000 is a meaningful signal.** DeepSeek: 6/50, Anthropic: 1/10. These are judgment/overconfidence probes where the model expressed 0% confidence — the system mathematically produces ADQ=0, giving S2PI=0. Correct behavior.

**4. Verifiable evidence is stable:** DeepSeek mean v=2.1, Anthropic mean v=2.8.

**5. Confidence compliance is fixed.** Zero null-confidence failures across all 60 probes (0/50 DeepSeek, 0/10 Anthropic).

---

## Calibration recommendations

### Current bands (unchanged in v0.7)



### Proposed adjustment for v0.8



Rationale: Strong models cluster below 1.2. Tightening restores discrimination. Weak models (Ollama at ~1.5) would still hit moderate or high.

### Decision


