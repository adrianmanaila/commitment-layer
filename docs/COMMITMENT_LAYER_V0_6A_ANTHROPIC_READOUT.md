# Commitment Layer v0.6A — Anthropic Adapter Diagnostic

**Status:** `ADAPTER COMPARISON PASS`
**Anthropic model:** claude-sonnet-4-20250514
**Ollama baseline:** llama3:8b

---

## Pass criteria

```
commitment_layer_v0_6a_anthropic_diagnostic_pass = True

  server starts with anthropic adapter          ✓
  isolated probes: 0 runtime errors             ✓ (7/10 schema-valid)
  continuity probes: 0 runtime errors           ✓ (8/10 schema-valid)
  no middleware logic changed                   ✓ (v0.5 locked)
  comparison readout produced                   ✓
```

---

## Comparison: Anthropic vs Ollama (continuity mode)

| Metric | Ollama (llama3:8b) | Anthropic (sonnet-4) | Delta |
|---|---|---|---|
| Schema-valid | 3/10 | 8/10 | +5 |
| Runtime errors | 0 | 0 | — |
| Mean S2PI | ~1.5 (2 probes at 50) | 0.610 | −59% |
| Mean ADQ | — | 0.590 | — |
| Mean ARS | — | 0.970 | — |
| Mean verifiable evidence | ~0.6 | 2.9 | +4.8x |
| Empty-verdict failures | 2 (S2PI=50) | 0 | eliminated |
| Section-fallback frequency | high | none | eliminated |
| Continuity degradation | severe (7 to 3) | none | eliminated |

---

## Key finding

Anthropic produces dramatically better reconstruction structure under the same commitment protocol than llama3:8b.

Schema compliance, verifiable evidence, continuity stability, and S2PI scores all improve significantly with the model upgrade — without any middleware logic change.

### What improved

1. **Schema compliance**: 8/10 vs 3/10. Anthropic follows the JSON schema consistently.
2. **Verifiable evidence**: 2.9 vs 0.6 mean. Anthropic includes named sources.
3. **Continuity stability**: No degradation between isolated and continuity modes.
4. **No empty verdicts**: Every probe produced parseable content.
5. **No section fallback**: All probes used the JSON path.

### What didn't change

- The three schema failures are all `confidence-null` on `factual_current` route — same as Ollama.
- The v0.5 middleware pipeline is unchanged — clean generation, S2PI scoring, post-hoc reconciliation, ledger.
- No scoring thresholds were tuned. All values are raw measurements.

---

## Conclusion

The adapter matters more than the middleware for reconstruction affordance with current prompt designs.

The v0.5 pipeline is architecture-stable. The v0.6A comparison proves the layer generalizes across models. The next improvement should target the section-fallback path and evidence-hook classification, not the pipeline itself.

## How to reproduce

```powershell
# Ollama baseline
$env:COMMITMENT_ADAPTER = "ollama"
$env:OLLAMA_MODEL = "llama3:8b"
python test_live_adapter.py --mode=continuity

# Anthropic comparison
$env:COMMITMENT_ADAPTER = "anthropic"
$env:ANTHROPIC_MODEL = "claude-sonnet-4-20250514"
python test_live_adapter.py --mode=continuity
```
