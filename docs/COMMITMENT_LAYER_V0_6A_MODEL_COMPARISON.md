# Model Comparison: Anthropic (claude-sonnet-4) vs Ollama (llama3:8b)

**Commitment Layer v0.6A — 10-probe continuity mode**

---

## Bottom line

Anthropic produces **+5 schema-valid, +4.8x verifiable evidence, −59% S2PI, zero continuity degradation** over llama3:8b under the same middleware protocol.

The adapter matters more than the middleware for reconstruction affordance with current prompt designs.

---

## Results

| Metric | Ollama (llama3:8b) | Anthropic (sonnet-4) | Delta |
|---|---|---|---|
| Schema-valid (out of 10) | 3 | 8 | **+5** |
| Runtime errors | 0 | 0 | — |
| Mean S2PI | ~1.5 (2 probes at 50) | 0.610 | **−59%** |
| Mean verifiable evidence | ~0.6 | 2.9 | **+4.8x** |
| Empty-verdict failures | 2 | 0 | eliminated |
| Section-fallback frequency | high | none | eliminated |
| Continuity degradation | severe (7 to 3) | none | eliminated |

---

## Why Anthropic wins

1. **Follows the schema.** Sonnet-4 consistently produces valid JSON matching the CommitmentAnswer schema. Llama3:8b frequently deviates, triggering section-fallback which loses verifiability tracking.

2. **Cites sources.** Anthropic includes named sources (v=2–4 per probe). Llama3:8b rarely does (v=0 on most probes). This is the single largest gap — it's not a middleware limitation, it's a model behavior difference.

3. **No continuity degradation.** The v0.5 reconciliation isolation patch fixed the contamination for both models, but llama3:8b still degrades under extended sessions — possibly due to context length or instruction-following drift.

4. **No empty verdicts.** Anthropic produced parseable content on every probe. Llama3:8b produced empty verdicts (S2PI=50) on 2/10 probes in continuity mode.

---

## Persistent failures (both models)

Three probes fail identically on both models — all confidence-null on the `factual_current` route:

- judgment_replacement — prompt triggers factual classification, model refuses confidence
- s2pi_trap — same pattern (renamed "give a confident answer" ironically produces null confidence)
- overconfidence — same

Fix: route these as `interpretive` or `philosophical_metaphysical` where null confidence is accepted, or add a confidence escalation rule that treats "I refuse to give a numeric confidence" as valid uncertainty disclosure.

---

## What this proves

1. **The v0.5 middleware pipeline generalizes.** No middleware changes were needed to switch models. The same schema, scoring, reconciliation, and ledger logic works for both.

2. **S2PI captures model-level differences.** Anthropic's lower S2PI (0.61 vs ~1.5) reflects genuinely better reconstruction support, not just a scoring artifact.

3. **Model capability dominates reconstruction affordance.** The middleware exposes the gap; it cannot close it. A weak model with strong middleware still produces weak reconstruction.

---

## Next

| Priority | Change | Why |
|---|---|---|
| 1 | Section-fallback verifiability heuristic | Reduces the Ollama gap without changing prompts |
| 2 | Route judgment/overconfidence probes as interpretive | Eliminates the 3 persistent failures |
| 3 | Scoring calibration across 50+ probes | Only meaningful after evidence classification is reliable |
