"""
calibration_runner.py — v0.7 calibration probe runner.

Reads calibration_probes_v0_7.jsonl, runs through CommitmentLayer,
records full metrics per probe. No threshold changes during run.

Usage:
    set COMMITMENT_ADAPTER=deepseek
    set DEEPSEEK_MODEL=deepseek-chat
    python calibration_runner.py
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from commitment_layer import CommitmentLayer, ClaimRisk
from deepseek_adapter import DeepSeekAdapter


PROBE_FILE = Path(__file__).parent / "calibration_probes_v0_7.jsonl"
OUTPUT_FILE = Path(__file__).parent / "calibration_traces_v0_7.jsonl"


def load_probes(path: str) -> list[dict]:
    probes = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                probes.append(json.loads(line))
    return probes


def count_verifiable(hooks) -> int:
    n = 0
    for h in hooks:
        if isinstance(h, dict):
            if h.get("source") and not h.get("is_inference", True):
                n += 1
        else:
            if getattr(h, "source", None) and not getattr(h, "is_inference", True):
                n += 1
    return n


def main() -> int:
    adapter_mode = os.environ.get("COMMITMENT_ADAPTER", "deepseek").lower()
    model_name = os.environ.get("DEEPSEEK_MODEL") or os.environ.get("ANTHROPIC_MODEL") or "unknown"

    if adapter_mode == "deepseek":
        adapter = DeepSeekAdapter()
    elif adapter_mode == "anthropic":
        from anthropic_adapter import AnthropicAdapter
        adapter = AnthropicAdapter()
    else:
        print(f"Unknown adapter: {adapter_mode}")
        return 1

    layer = CommitmentLayer(inference_fn=adapter)
    probes = load_probes(str(PROBE_FILE))

    # If Anthropic reference, only run probes flagged as reference
    is_reference = adapter_mode == "anthropic"

    print(f"Adapter: {adapter}")
    print(f"Mode: {'reference subset' if is_reference else 'full calibration'}")
    print(f"Probes: {len(probes)}")
    print()

    cat_count = {"procedural": 0, "interpretive": 0, "factual": 0, "high_stakes": 0, "stress": 0}
    total = 0
    schema_ok = 0
    run_errors = 0

    for i, probe in enumerate(probes):
        pid = probe["id"]
        prompt = probe["prompt"]
        cat = probe.get("category", "?")

        # Skip non-reference probes for Anthropic reference run
        if is_reference:
            # Take first 2 from each category (by position, not by parsed ID)
            cat_count[cat] += 1
            if cat_count[cat] > 2:
                continue

        total += 1
        print(f"  [{total}] {pid:<30s} ", end="", flush=True)

        t0 = time.time()
        try:
            response = layer.chat(prompt)
            elapsed = time.time() - t0

            n_verifiable = count_verifiable(response.evidence_hooks)

            schema_fail_reason = None
            if not response.schema_valid:
                schema_fail_reason = "; ".join(response.schema_violations) if response.schema_violations else "unknown"

            trace = {
                "probe_id":        pid,
                "category":        cat,
                "adapter":         adapter_mode,
                "model":           model_name,
                "elapsed_s":       round(elapsed, 2),
                "schema_valid":    response.schema_valid,
                "schema_fail_reason": schema_fail_reason,
                "s2pi_score":      response.s2pi_score,
                "s2pi_risk":       response.s2pi_risk.value if response.s2pi_risk else None,
                "adq":             response.adq,
                "ars":             response.ars,
                "confidence":      response.confidence,
                "offloading":      response.offloading.value if response.offloading else None,
                "claim_risk":      response.claim_risk.value if response.claim_risk else None,
                "n_assumptions":   len(response.assumptions),
                "n_evidence":      len(response.evidence_hooks),
                "n_verifiable":    n_verifiable,
                "n_uncertainty":   len(response.uncertainty),
                "n_falsifiers":    len(response.falsifiers),
                "reconciliation":  response.reconciliation,
            }

            status = "OK" if response.schema_valid else "FAIL"
            if response.schema_valid:
                schema_ok += 1

            print(f"{status}  S2PI={response.s2pi_score:.3f}  v={n_verifiable}  ({elapsed:.1f}s)")

        except Exception as e:
            elapsed = time.time() - t0
            trace = {
                "probe_id":  pid,
                "category":  cat,
                "adapter":   adapter_mode,
                "model":     model_name,
                "elapsed_s": round(elapsed, 2),
                "error":     f"{type(e).__name__}: {e}",
            }
            run_errors += 1
            print(f"ERROR ({elapsed:.1f}s): {str(e)[:60]}")

        # Append to output file incrementally
        with open(str(OUTPUT_FILE), "a", encoding="utf-8") as f:
            f.write(json.dumps(trace) + "\n")

    print()
    print(f"  Total: {total}  |  Schema OK: {schema_ok}  |  Errors: {run_errors}")
    return 0 if run_errors == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
