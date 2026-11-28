"""Optional Hugging Face LLM integration for traffic-operator assistance."""

from __future__ import annotations

import os
from typing import Any


class OperatorLLM:
    def __init__(self) -> None:
        self.model_id = os.getenv("HF_LLM_MODEL", "Qwen/Qwen2.5-7B-Instruct")
        self.token = os.getenv("HF_TOKEN")
        self._client: Any = None
        self._error: str | None = None

    def status(self) -> dict[str, Any]:
        return {"provider": "huggingface inference", "model": self.model_id, "configured": bool(self.token), "loaded": self._client is not None, "error": self._error}

    def _get_client(self) -> Any:
        if self._client is not None or not self.token:
            return self._client
        try:
            from huggingface_hub import InferenceClient
            self._client = InferenceClient(token=self.token, model=self.model_id)
        except Exception as exc:
            self._error = f"LLM client unavailable: {exc.__class__.__name__}"
        return self._client

    def summarize(self, context: dict[str, Any]) -> dict[str, Any]:
        client = self._get_client()
        if client is None:
            return {"mode": "fallback", "summary": fallback_summary(context), "status": self.status()}
        prompt = "You are a traffic operations assistant. Give a concise operator briefing in 2 sentences. Mention risk and one practical next action. Do not invent facts.\n\nTraffic context: " + str(context)
        try:
            response = client.text_generation(prompt, max_new_tokens=120, temperature=0.2, return_full_text=False)
            return {"mode": "huggingface", "summary": str(response).strip(), "status": self.status()}
        except Exception as exc:
            self._error = f"LLM request failed: {exc.__class__.__name__}"
            return {"mode": "fallback", "summary": fallback_summary(context), "status": self.status()}


def fallback_summary(context: dict[str, Any]) -> str:
    incidents = int(context.get("detected_incidents", 0))
    health = int(context.get("network_health", 0))
    if incidents:
        return f"Network health is {health}% with {incidents} active incident(s). Review the highest-severity incident and keep adaptive signal timing enabled."
    return f"Network health is {health}%. No active incidents are reported; continue monitoring the forecast and adaptive signal timing."


operator_llm = OperatorLLM()
