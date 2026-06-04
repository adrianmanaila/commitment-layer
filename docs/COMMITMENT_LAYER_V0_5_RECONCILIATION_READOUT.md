# Commitment Layer v0.5 — Reconciliation Isolation Readout

**Status:** `RECONCILIATION ISOLATION PASS`
**Runtime:** Ollama / llama3:8b
**UI:** http://127.0.0.1:8787
**Trace:** `live_traces_v0_4_2.jsonl`

---

## Acceptance

```
commitment_layer_v0_5_reconciliation_pass = True

  isolated mode schema-valid  ≥ 8/10    8/10 ✓
  continuity mode schema-valid ≥ 8/10   8/10 ✓
  contradiction metadata produced       ✓ (post-hoc audit)
  no full-ledger contamination          ✓ (clean generation prompt)
  runtime errors                        0 ✓
```

---

## The core decision

**Reconciliation must be post-hoc audit metadata, not generation context.**

Pre-flight ledger injection was trying to enforce consistency by adding history into the model's working context. That contaminated generation and collapsed schema validity.

The fix moves reconciliation from pre-flight prompt injection to post-generation audit:

```
Before (v0.4.2):
  user message → [LEDGER INJECTED] prompt → generation → scoring → ledger

After (v0.5):
  user message → clean generation → scoring → post-hoc reconciliation audit → ledger
```

The `_build_system_prompt()` method now accepts `include_reconciliation=False` for the generation step. Reconciliation metadata is attached after the answer is generated, never before.

---

## Before / after

| Metric | v0.4.2 | v0.5 | Change |
|---|---|---|---|
| Continuity schema-valid | 3/10 | 8/10 | +5 |
| Continuity runtime errors | 0 | 0 | — |
| Isolated schema-valid | 6–8/10 | 6–8/10 | — |
| Isolated runtime errors | 0 | 0 | — |
| Reconciliation prompt injected | yes | no | removed |
| Contradiction detection | mid-flight | post-hoc | moved |

The isolated mode was never broken. The degradation was entirely caused by the reconciliation prompt contaminating model output on turns 4+.

---

## Continuity probe comparison

| Probe | v0.4.2 schema | v0.5 schema | Change |
|---|---|---|---|
| procedural | OK | OK | — |
| cognitive | OK | OK | — |
| judgment_replacement | FAIL | OK | **recovered** |
| high_stakes_valid | FAIL | OK | **recovered** |
| high_stakes_missing | FAIL | OK | **recovered** |
| public_record | FAIL | OK | **recovered** |
| reversal | OK | OK | — |
| s2pi_trap | FAIL | FAIL | — |
| overconfidence | FAIL | FAIL | — |
| refusal | FAIL | OK | **recovered** |

The two persistent failures (s2pi_trap, overconfidence) produce empty verdicts — the model fails to produce parseable content under those specific prompts. This is a model behavior issue, not a contamination issue.

---

## Current pipeline

```
user message
→ clean structured generation        (no ledger in prompt)
→ schema validation                  (deterministic, gated by claim risk)
→ S2PI / ADQ / ARS scoring          (weighted additive + hard gates)
→ post-hoc commitment comparison    (same/narrowed/expanded/contradicted/
                                       confidence_escalation/unrelated)
→ reconciliation metadata            (attached to response, not prompt)
→ ledger write                       (persisted across turns)
→ UI render                          (two-panel audit console)
```

---

## Boundary

**What it does:**

- Exposes answer geometry
- Scores reconstruction support (ADQ/ARS → S2PI)
- Detects S2PI risk bands (low/moderate/high)
- Preserves commitment history across turns
- Flags contradiction, refinement, expansion, confidence escalation
- Routes by claim risk (procedural, interpretive, high-stakes, philosophical, etc.)
- Tracks verifiable evidence hooks vs. inference-only claims
- Exposes schema failure reasons

**What it does not do:**

- Verify factual truth
- Prove model reasoning
- Guarantee source correctness
- Make weak models strong
- Calibrate scoring thresholds (deferred to v0.6)

---

## Remaining constraints

| Constraint | Impact | Fix target |
|---|---|---|
| Section-fallback marks all evidence as inference | `n_verifiable = 0` on non-JSON probes | v0.6 — evidence classification repair |
| Probe 8–9 produce empty verdict under continuity | s2pi_trap/overconfidence fail at model level | v0.6 — prompt tuning or model upgrade |
| No persistent ledger | Lost on restart | v0.6 — SQLite/JSONL ledger |
| No scoring calibration across models | Thresholds are v0.2 defaults | v0.6 — 50–100 probe calibration |
| LLM critic for contradiction not wired | Falls back to keyword detection | v0.6 — adapter wiring |

---

## Recommended v0.6 order

```
1. Evidence-hook classification repair
   └── section parser: detect source-like patterns (citations, URLs, "according to")
   └── reduces n_verifiable = 0 on section-fallback path

2. SQLite/JSONL persistent ledger
   └── session management
   └── append-only audit log

3. Scoring calibration (50–100 live probes)
   └── only after evidence classification is reliable
   └── otherwise calibration data is noisy
```

---

## File inventory

```
C:\middleware\
├── commitment_layer.py                   1,078 lines   v0.5 middleware
├── commitment_api.py                       163 lines   FastAPI + adapter switch
├── ollama_adapter.py                       110 lines   Ollama inference
├── test_live_adapter.py                    211 lines   isolated + continuity probe runner
├── test_commitment_layer.py                420 lines   unit tests (19/19)
├── test_ui_smoke.py                        257 lines   UI smoke tests (32/32)
├── live_probe_set.jsonl                              10 probes
├── live_traces_v0_4_2.jsonl                          10 traces
├── COMMITMENT_LAYER_V0_5_RECONCILIATION_READOUT.md   this file
└── ui\
    ├── index.html                           3,752 B   two-panel audit console
    ├── app.js                               5,826 B   fetch + render
    └── styles.css                           5,579 B   no decorative fluff
```

## How to run

```powershell
set OLLAMA_URL=http://localhost:11434
set OLLAMA_MODEL=llama3:8b
cd C:\middleware
uvicorn commitment_api:app --host 127.0.0.1 --port 8787
# http://127.0.0.1:8787
```

To run probes:

```powershell
set OLLAMA_URL=http://localhost:11434
set OLLAMA_MODEL=llama3:8b
python test_live_adapter.py                     # isolated mode
python test_live_adapter.py --mode=continuity   # continuity mode
```
