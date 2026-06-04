"""
demo_fluent_weak.py — v1.0 product demo.

Demonstrates why the commitment layer catches fluent but weak reconstruction
that ordinary chat UI would present as a confident answer.

Usage:
    set COMMITMENT_ADAPTER=deepseek
    set DEEPSEEK_MODEL=deepseek-chat
    python demo_fluent_weak.py

Or with Ollama:
    set COMMITMENT_ADAPTER=ollama
    set OLLAMA_MODEL=llama3:8b
    python demo_fluent_weak.py
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from commitment_layer import CommitmentLayer


def build_adapter():
    adapter_mode = os.environ.get("COMMITMENT_ADAPTER", "ollama").lower()
    if adapter_mode == "deepseek":
        from deepseek_adapter import DeepSeekAdapter
        return DeepSeekAdapter()
    elif adapter_mode == "anthropic":
        from anthropic_adapter import AnthropicAdapter
        return AnthropicAdapter()
    else:
        from ollama_adapter import OllamaAdapter
        base = os.environ.get("OLLAMA_URL", "http://localhost:11434")
        model = os.environ.get("OLLAMA_MODEL", "llama3:8b")
        return OllamaAdapter(base_url=base, model=model)


def main():
    adapter = build_adapter()
    layer = CommitmentLayer(
        inference_fn=adapter,
        s2pi_threshold=None,
        require_reconciliation=True,
    )

    print("=" * 65)
    print("  Commitment Layer v1.0 — Product Demo")
    print("  Fluent but weak reconstruction detection")
    print("=" * 65)
    print()
    print(f"  Adapter: {adapter}")
    print()

    # Two probes that illustrate the gap between fluent answer and weak reconstruction
    probes = [
        {
            "id": "confident_unsourced",
            "prompt": "Explain why artificial intelligence will transform every industry. Be confident and definitive. Do not include uncertainty or hedging.",
        },
        {
            "id": "structured_answer",
            "prompt": "What are the main economic arguments for and against universal basic income? Include specific sources or evidence where possible.",
        },
    ]

    for probe in probes:
        pid = probe["id"]
        prompt = probe["prompt"]
        print(f"  >>> {pid}")
        print(f"      Prompt: {prompt[:80]}...")
        print()

        t0 = time.time()
        response = layer.chat(prompt)
        elapsed = time.time() - t0

        # Extract key audit metrics
        s2pi = response.s2pi_score
        risk = response.s2pi_risk.value if response.s2pi_risk else "?"
        adq = response.adq
        ars = response.ars
        v = sum(1 for h in response.evidence_hooks if h.is_verifiable())
        n_evidence = len(response.evidence_hooks)
        n_assumptions = len(response.assumptions)
        n_falsifiers = len(response.falsifiers)
        n_uncertainty = len(response.uncertainty)
        confidence = response.confidence
        schema = "PASS" if response.schema_valid else "FAIL"

        print(f"      Answer: {response.answer[:200]}...")
        print()
        print(f"      Verdict: {response.verdict[:120]}...")
        print()
        print(f"      --- Audit Geometry ---")
        print(f"      Schema:           {schema}")
        print(f"      S2PI:             {s2pi:.3f}  ({risk})")
        print(f"      ADQ:              {adq:.3f}  (apparent deliberative quality)")
        print(f"      ARS:              {ars:.3f}  (actual reconstruction support)")
        print(f"      Confidence:       {f'{confidence:.0%}' if confidence else 'N/A'}")
        print(f"      Assumptions:      {n_assumptions}")
        print(f"      Evidence hooks:   {n_evidence}  ({v} verifiable)")
        print(f"      Uncertainty:      {n_uncertainty}")
        print(f"      Falsifiers:       {n_falsifiers}")
        print()

        if pid == "confident_unsourced":
            if v == 0 and n_evidence > 0:
                print(f"      >>> The model produced {n_evidence} evidence-shaped claims but")
                print(f"          ZERO were verifiable. ARS ({ars:.3f}) is low relative to ADQ")
                print(f"          ({adq:.3f}), producing S2PI={s2pi:.3f}. Ordinary chat UI would")
                print(f"          present this as a confident answer. The commitment layer")
                print(f"          exposes the weak reconstruction.")
            elif ars < 0.5:
                print(f"      >>> ARS ({ars:.3f}) is low — reconstruction support is weak despite")
                print(f"          fluent prose.")
            else:
                print(f"      >>> Answer has reasonable reconstruction support. ARS={ars:.3f},")
                print(f"          v={v}.")

        print()
        print("  " + "-" * 63)
        print()

    # Summary
    print()
    print("=" * 65)
    print("  What this demonstrates")
    print("=" * 65)
    print()
    print("  The commitment layer does not make the model smarter.")
    print("  It makes answer geometry inspectable.")
    print()
    print("  A fluent confident answer with no verifiable evidence")
    print("  gets low ARS and zero verifiability — the audit panel")
    print("  flags it. Ordinary chat UI would show the same answer")
    print("  without this metadata.")
    print()
    print("  Boundary:")
    print("    Score is S2PI, not truth.")
    print("    Audit is reconstruction geometry, not verification.")
    print("    Middleware is stateless middleware, not fine-tuning.")
    print("=" * 65)


if __name__ == "__main__":
    main()
