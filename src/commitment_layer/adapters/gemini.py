"""
gemini_adapter.py — Commitment Layer v0.6B Gemini adapter.

Reads:
  GEMINI_API_KEY    required
  GEMINI_MODEL      required (no default — fail closed)

Usage:
    from gemini_adapter import GeminiAdapter
    adapter = GeminiAdapter()
    layer = CommitmentLayer(inference_fn=adapter)
"""

from __future__ import annotations

import os
from typing import Any


class GeminiAdapter:
    """
    Gemini adapter for Commitment Layer.
    Fails closed unless GEMINI_API_KEY and GEMINI_MODEL are set.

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
            import google.generativeai as genai
        except ImportError as exc:
            raise ImportError(
                "Missing Gemini SDK. Install with: pip install google-generativeai"
            ) from exc

        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is not set. "
                "Set it with: [Environment]::SetEnvironmentVariable("
                '"GEMINI_API_KEY", "...", "User")'
            )

        model_name = model or os.environ.get("GEMINI_MODEL")
        if not model_name:
            raise RuntimeError(
                "GEMINI_MODEL is not set. "
                "This adapter fails closed without an explicit model."
            )

        genai.configure(api_key=api_key)
        self.client = genai.GenerativeModel(model_name=model_name)
        self.model = model_name
        self.max_tokens = max_tokens
        self.temperature = temperature

    def __call__(self, messages: list[dict[str, Any]], system: str) -> str:
        # Build Gemini-format history from message list
        history = []
        for msg in messages:
            role = msg.get("role")
            content = msg.get("content", "")
            if role == "system":
                continue
            if role == "assistant":
                history.append({"role": "model", "parts": [str(content)]})
            else:
                history.append({"role": "user", "parts": [str(content)]})

        chat = self.client.start_chat(history=history)

        response = chat.send_message(
            system,
            generation_config={
                "max_output_tokens": self.max_tokens,
                "temperature": self.temperature,
            },
        )

        return response.text.strip()

    def __repr__(self) -> str:
        return f"GeminiAdapter(model={self.model})"
