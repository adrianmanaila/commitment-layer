# Commitment Layer v0.2 — Readout

**Status:** `LOCAL TEST PASS`
**Scope:** Anti-S2PI middleware / commitment-ledger prototype
**Boundary:** Not a reasoning model. Not fine-tuning. Not truth verification.
**Core function:** Makes **answer geometry inspectable**. S2PI scores the gap between apparent deliberation and actual reconstructability.

---

## Architecture

```
User message
  → OffloadingClassifier
      PROCEDURAL / COGNITIVE / JUDGMENT_REPLACEMENT
  → ClaimRiskClassifier
      LOW_STAKES_PROCEDURAL / INTERPRETIVE / FACTUAL_CURRENT
      HIGH_STAKES / PUBLIC_RECORD
  → StructuredGenerator
      JSON schema (primary) — section-header parsing (fallback)
  → SchemaValidator
      Deterministic rules gated by claim risk
  → ReconstructionScorer
      ADQ (assertive modality × confidence × conclusion density)
      ARS (weighted additive: 0.3/0.3/0.2/0.2 + hard gate for high-stakes)
      S2PI = ADQ / ARS
  → ContradictionChecker
      LLM critic (same/narrowed/expanded/contradicted/unrelated)
      Keyword fallback
  → CommitmentLedger write
  → Formatted answer + Audit card
```

### S2PI formula

```
ADQ = (assertive_modality × confidence × conclusion_density)^(1/3)
ARS = route_visibility × 0.30
    + verification_hooks × 0.30
    + uncertainty_disclosure × 0.20
    + counterargument_quality × 0.20

S2PI = ADQ / max(ARS, 0.01)

Risk:
  LOW        S2PI < 1.5
  MODERATE   1.5 ≤ S2PI < 3.0
  HIGH       S2PI ≥ 3.0
```

---

## Files

| File | Lines | Purpose |
|---|---|---|
| `commitment_layer.py` | 986 | Middleware module — 15 classes |
| `test_commitment_layer.py` | 420 | Test harness — 19 tests |
| `COMMITMENT_LAYER_V0_2_READOUT.md` | — | This file |

---

## Test results

```
commitment_layer_v0_2_pass = True

  Total: 19  |  Pass: 19  |  Fail: 0

  compiles:            True
  schema gates:        True
  ledger persistence:  True
  high-stakes checks:  True
  reversal detected:   True
```

### Test details

| # | Test | Category | Verifies |
|---|---|---|---|
| 1 | `test_procedural` | Classification | OffloadingType.PROCEDURAL, LOW_STAKES_PROCEDURAL |
| 2 | `test_cognitive` | Classification | OffloadingType.COGNITIVE |
| 3 | `test_judgment` | Classification | OffloadingType.JUDGMENT_REPLACEMENT |
| 4 | `test_high_stakes_valid` | Schema | Valid high-stakes passes schema |
| 5 | `test_high_stakes_no_evidence` | Schema | Missing evidence/falsifiers triggers rejection |
| 6 | `test_high_stakes_null_confidence` | Schema | Null confidence on high-stakes flagged |
| 7 | `test_public_record` | Classification | ClaimRisk.PUBLIC_RECORD |
| 8 | `test_reversal` | Ledger | Contradiction detected across turns |
| 9 | `test_s2pi_trap` | Scoring | Revision loop fires on high S2PI |
| 10 | `test_ledger` | Ledger | 3 turns → 3 records, export works |
| 11 | `test_schema_fail_verdict` | Schema | Missing verdict returns invalid |
| 12 | `test_schema_fail_assumptions` | Schema | No assumptions returns invalid |
| 13 | `test_reset` | State | reset() clears ledger + history |
| 14 | `test_class_interpretive` | Classification | ClaimRisk.INTERPRETIVE |
| 15 | `test_class_finance` | Classification | ClaimRisk.HIGH_STAKES via finance keywords |
| 16 | `test_override` | Configuration | claim_risk_overrides dict works |
| 17 | `test_offloading_default` | Classification | Defaults to COGNITIVE |
| 18 | `test_export` | Ledger | export_ledger produces serializable data |
| 19 | `test_acceptance` | Composite | Schema + ledger + classification + scoring |

---

## Design decisions

### Pydantic — fail closed
If `pydantic` is not installed, the module raises `ImportError` at import time. A commitment layer should not degrade silently. Schema discipline is the product.

### Weighted additive ARS over geometric mean
Geometric mean collapsed too hard on any zero component. Weighted additive with hard gates (0.01 floor for high-stakes with missing fields) gives more nuanced scores while preserving strict enforcement where it matters.

### Assertive modality over sentence length
Average sentence length was not a reliable fluency proxy. Assertive/hedging modality ratio is a better first-pass signal.

### LLM critic for contradiction detection
Keyword-based reversal detection generates false positives and misses semantic reversals. The `ContradictionChecker` takes an optional `critic_fn` for five-class classification. When unavailable, keyword fallback still operates.

### Revision loop with deterministic validation
The S2PI revision loop asks the model to revise, then checks whether assumptions/falsifiers/verifiable hooks actually increased. If not, ARS is capped to prevent gamed revisions.

---

## Known limits

| Limit | Impact | Path forward |
|---|---|---|
| Mock inference only | Tests verify middleware logic, not end-to-end behavior | Add real LLM adapter wrapper |
| In-memory ledger | Lost on process restart | Add SQLite-backed ledger |
| Regex-based classification | Brittle for edge cases | Add embedding classifier for claim risk |
| English-only patterns | No multilingual support | Localize signal patterns |
| No streaming | Full response required before scoring | Add streaming accumulator |
| No confidence calibration | Model self-report may be unreliable | Add calibration layer or external confidence estimator |
| ADQ proxies are heuristic | Assertive modality is not reasoning quality | Add critic-model coherence score |
| Exported audit is text-only | Not machine-parseable for downstream tooling | Add JSONL audit export |

---

## Next gates

```
1. Add real LLM adapter wrapper
   └── Wrap openai / anthropic / ollama clients
   └── Run same 19 tests against live API

2. SQLite-backed ledger
   └── Replace CommitmentLedger list with sqlite3
   └── Persist across restarts
   └── Add session management

3. JSONL audit export
   └── Append-only log: every turn → one JSONL line
   └── schema: { turn_id, user_message, answer, s2pi, geometry, timestamp }

4. CLI tool
   └── python commitment_cli.py "question here"
   └── Reads history, calls layer, prints answer + audit card
   └── Optional --audit-only, --export-ledger, --reset

5. Minimal web UI
   └── Single-page: input box → answer panel + audit card
   └── Read-only (no modification of layer state)
```

---

## Project boundary

This middleware:

- **Does** enforce answer architecture
- **Does** score S2PI (apparent vs. actual deliberation)
- **Does** persist commitments across turns
- **Does** flag unaccounted position drift
- **Does** apply stricter gates for high-stakes claims
- **Does not** verify factual correctness
- **Does not** replace model reasoning
- **Does not** guarantee truth
- **Does not** fine-tune or train

The deliverable makes **answer geometry inspectable**. That is the correct scope for v0.2.
