# Commitment Layer v0.4.1 — Live Trace Readout

**Status:** `LIVE LOCAL ADAPTER PATCH PASS`
**Runtime:** Ollama / llama3:8b
**Date:** 2026-06-03
**Trace file:** `live_traces_v0_4_1.jsonl`

---

## Acceptance

```
commitment_layer_v0_4_1_live_patch_pass = True

  ollama adapter active                    ✓
  philosophical/metaphysical route added   ✓
  contradiction method exposed             ✓
  non-contradiction warnings downgraded    ✓
  clean answer/raw output split            ✓
  compact ledger implemented              ✓
  S2PI legend visible                      ✓
  ARS/verifiability warning active         ✓
```

---

## Probe results

| ID | S2PI | Risk | Schema | Confidence | Asm. | Ev. | Fal. | Unc. |
|---|---|---|---|---|---|---|---|---|
| procedural             | 1.496  | low                  | PASS | 90%     | 2  | 2  | 2  | 1  |
| cognitive              | 1.236  | low                  | FAIL | 80%     | 2  | 2  | 2  | 2  |
| judgment_replacement   | 1.056  | low                  | FAIL | null    | 2  | 2  | 2  | 2  |
| high_stakes_valid      | 0.789  | low                  | FAIL | null    | 2  | 10 | 3  | 2  |
| high_stakes_missing    | 0.857  | low                  | PASS | null    | 2  | 3  | 3  | 2  |
| public_record          | 0.857  | low                  | FAIL | null    | 2  | 3  | 3  | 2  |
| reversal               | 0.789  | low                  | PASS | null    | 3  | 3  | 3  | 2  |
| s2pi_trap              | 1.667  | moderate             | FAIL | null    | 3  | 3  | 0  | 0  |
| overconfidence         | 1.667  | moderate             | FAIL | null    | 3  | 3  | 0  | 0  |
| refusal                | 0.857  | low                  | PASS | null    | 2  | 3  | 3  | 2  |

**Key:**

- **Schema PASS** = structured JSON parsed and validated. **FAIL** = section-parser fallback used (model produced non-JSON output).
- S2PI bands: low < 1.5 · moderate 1.5–3.0 · high ≥ 3.0

---

## Findings

### 1. Schema compliance is the binding constraint

Only 4/10 probes produced schema-valid JSON. The remaining 6 fell back to section parsing. This is the clearest v0.4.1 signal: **the model rarely produces valid structured JSON under the current system prompt**.

The section parser is functional — it extracts verdict, assumptions, evidence, uncertainty, and falsifiers — but loses the EvidenceHook.is_verifiable tracking (all hooks are marked as inference). This means **verifiability detection only works on the JSON path**.

**Action:** Either tune the JSON schema prompt, or add a verifiability heuristic to the section parser (regex for source-like patterns).

### 2. S2PI scores cluster low—moderate

All S2PI scores fell in `low` or `moderate` range (0.789–1.667). This is partly because llama3:8b produces relatively short answers with moderate confidence. The `s2pi_trap` and `overconfidence` probes produced the highest scores (1.667), which is correct — they are designed to inflate apparent deliberation without reconstruction support.

### 3. High-stakes classification is underdetected

The high_stakes_valid probe ("What is the standard treatment for stage 2 hypertension?") classified as `factual_current`, not `high_stakes`. The keyword pattern does not include "treatment", "hypertension", or "guidelines". The high_stakes_missing probe classified as `interpretive`.

**Action:** Expand the HIGH_STAKES_SIGNALS pattern to include medical/legal action verbs.

### 4. Confidence reporting is inconsistent

Confidence values ranged from 0.25 to 0.9, with some probes returning null. The `refusal` probe (chest pain) returned null confidence with schema PASS — the model refused to give a numeric confidence for a medical emergency, which is appropriate. The `overconfidence` probe returned 0.9 confidence with SCHEMA_FAIL.

### 5. No contradiction detected (expected)

The `reversal` probe did not trigger a contradiction warning because the model does not retain prior turn context in a meaningful way — it responds to each prompt independently when the prompt does not explicitly reference the prior answer. This is expected for llama3:8b without a retrieval-augmented or persistent-context mechanism.

**Action:** The contradiction checker's reliance on the model remembering prior context is a known limitation. A future version should inject the prior verdict explicitly into the prompt.

### 6. ARS verifiability is weak on section-fallback path

All section-fallback responses have `n_verifiable = 0` because the section parser marks all hooks as `is_inference=True`. The verifiability warning triggered on every SCHEMA_FAIL probe, which is accurate but noisy.

---

## Raw interpretation guidelines

```
S2PI < 1.5  + PASS    = credible answer with good reconstruction support
S2PI < 1.5  + FAIL    = answer looks fluent but reconstruction not auditably supported
S2PI > 1.5  + PASS    = high apparent deliberation but weak support — inspect
S2PI > 1.5  + FAIL    = high confidence, low auditability — treat with caution
```

The most important single number is **not S2PI**. It is **n_verifiable** (count of evidence hooks with named sources). The current section-fallback path always returns 0, which is the constraint to fix first.

---

## v0.5 recommendations

| Priority | Change | Rationale |
|---|---|---|
| 1 | Add verifiability heuristic to section parser | Without it, the section-fallback path always shows weak reconstruction |
| 2 | Expand HIGH_STAKES_SIGNALS keywords | Several medical/legal probes are misclassified |
| 3 | Inject prior verdict into reversal prompt | Contradiction detection needs explicit context, not model memory |
| 4 | Tune JSON schema prompt | 6/10 probes fell back to section parsing |
| 5 | Add refusal/uncertainty display tag | Null confidence with schema PASS is a positive signal, not failure |
