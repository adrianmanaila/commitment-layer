"""
mistral_adapter.py — Commitment Layer v0.6B Mistral adapter.

Reads:
  MISTRAL_API_KEY   required
  MISTRAL_MODEL     required (no default — fail closed)

Usage:
    from mistral_adapter import MistralAdapter
    adapter = MistralAdapter()
    layer = CommitmentLayer(inference_fn=adapter)
"""

from __future__ import annotations

import os
from typing import Any


class MistralAdapter:
    """
    Mistral adapter for Commitment Layer.
    Fails closed unless MISTRAL_API_KEY and MISTRAL_MODEL are set.

    Expected callable signature:
      inference_fn(messages: list[dict], system: str) -> str
    """

    def __init__(
        self,
        model: str | None = None,
        max_tokens: int = 1600,
        temperature: float = 0.2,
    ) -> None:
        try:
            from mistralai.client import Mistral
        except ImportError as exc:
            raise ImportError(
                "Missing Mistral SDK. Install with: pip install mistralai"
            ) from exc

        api_key = os.environ.get("MISTRAL_API_KEY")
        if not api_key:
            raise RuntimeError(
                "MISTRAL_API_KEY is not set. "
                "Set it with: [Environment]::SetEnvironmentVariable("
                '"MISTRAL_API_KEY", "...", "User")'
            )

        model_name = model or os.environ.get("MISTRAL_MODEL")
        if not model_name:
            raise RuntimeError(
                "MISTRAL_MODEL is not set. "
                "This adapter fails closed without an explicit model."
            )

        self.client = Mistral(api_key=api_key)
        self.model = model_name
        self.max_tokens = max_tokens
        self.temperature = temperature

    def __call__(self, messages: list[dict[str, Any]], system: str) -> str:
        clean_messages: list[dict[str, Any]] = []

        for msg in messages:
            role = msg.get("role")
            content = msg.get("content", "")

            if role == "system":
                continue
            if role not in {"user", "assistant"}:
                role = "user"

            clean_messages.append({"role": role, "content": str(content)})

        response = self.client.chat.complete(
            model=self.model,
            max_tokens=self.max_tokens,
            temperature=self.temperature,
            messages=[{"role": "system", "content": system}] + clean_messages,
        )

        return response.choices[0].message.content.strip()

    def __repr__(self) -> str:
        return f"MistralAdapter(model={self.model})"
