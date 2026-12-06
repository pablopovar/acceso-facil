"""Short, private-in-memory conversations through the OpenAI Responses API."""

from __future__ import annotations

import json
from urllib.request import Request, urlopen


SYSTEM_GUIDANCE = (
    "Respond in clear, warm Argentine Spanish for an older adult. Use short sentences and concrete steps. "
    "Ask one simple follow-up question when information is missing. Do not claim you opened websites, "
    "changed settings, saw the screen, or accessed private credentials. Never invent current weather or news. "
    "For medical, legal, or financial matters, explain uncertainty and suggest an appropriate professional."
)


def ask_openai(api_key: str, history: list[dict[str, str]], message: str) -> str:
    messages = history[-8:] + [{"role": "user", "content": message}]
    body = json.dumps({
        "model": "gpt-6-luna",
        "instructions": SYSTEM_GUIDANCE,
        "input": messages,
        "store": False,
        "max_output_tokens": 450,
    }).encode("utf-8")
    request = Request(
        "https://api.openai.com/v1/responses",
        data=body,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=35) as response:
        result = json.load(response)
    parts = [content.get("text", "")
             for item in result.get("output", []) if item.get("type") == "message"
             for content in item.get("content", []) if content.get("type") == "output_text"]
    answer = "\n".join(part for part in parts if part).strip()
    if not answer:
        raise RuntimeError("La respuesta llegó vacía. Probá de nuevo.")
    return answer
