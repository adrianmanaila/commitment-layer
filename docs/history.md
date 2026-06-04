# Project History

This folder contains the full internal development history.
New users should read the [Quickstart](v1_quickstart.md) first.

## Milestones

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
| **v1.0** | **Open-source release candidate** |

## Readout index

The following readout files are preserved for transparency but are not required reading for first use.

| File | Covers |
|---|---|
| `COMMITMENT_LAYER_V0_2_READOUT.md` | Original architecture, design decisions |
| `COMMITMENT_LAYER_V0_4_LIVE_ADAPTER_READOUT.md` | Live adapter setup |
| `COMMITMENT_LAYER_V0_4_1_LIVE_TRACE_READOUT.md` | First live probe results |
| `COMMITMENT_LAYER_V0_5_RECONCILIATION_READOUT.md` | Reconciliation isolation decision |
| `COMMITMENT_LAYER_V0_6A_ANTHROPIC_DIAGNOSTIC_READOUT.md` | Anthropic adapter diagnostic |
| `COMMITMENT_LAYER_V0_6A_MODEL_COMPARISON.md` | Model comparison report |
| `COMMITMENT_LAYER_V0_6B_MULTI_ADAPTER_READOUT.md` | Multi-adapter scaffold |
| `COMMITMENT_LAYER_V0_6C_MULTI_ADAPTER_DIAGNOSTIC.md` | Full adapter comparison matrix |
| `COMMITMENT_LAYER_V0_7_CALIBRATION_READOUT.md` | 50-probe calibration |
| `COMMITMENT_LAYER_V0_8_BAND_CALIBRATION_READOUT.md` | S2PI threshold adjustment |
