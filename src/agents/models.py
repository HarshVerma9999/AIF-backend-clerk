"""Model backends for the agents. All free and local: no paid API, nothing leaves the laptop.

  OllamaModel    a local model served by Ollama (https://ollama.com), with tool calling
  ScriptedModel  replays fixed replies: for tests of the tool loop (deterministic, no model needed)
The stub agents in roles.py need no model at all; they are what the fast tests and the default bench use.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field

DEFAULT_OLLAMA_MODEL = "qwen2.5:7b-instruct"     # free, tool calling; any Ollama model with tools works


@dataclass
class ToolCall:
    name: str
    args: dict


@dataclass
class Reply:
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)


class OllamaModel:
    def __init__(self, model: str = DEFAULT_OLLAMA_MODEL, host: str = "http://localhost:11434", seed: int = 7):
        import ollama
        self.name, self.host, self.seed = model, host, seed
        self.client = ollama.Client(host=host)

    def available(self) -> tuple[bool, str]:
        try:
            names = [m.model for m in self.client.list().models]
        except Exception as e:                                          # noqa: BLE001
            return False, f"Ollama is not running at {self.host} ({type(e).__name__})"
        if not any(n == self.name or n.split(":")[0] == self.name for n in names):
            return False, f"model {self.name} is not pulled (have: {', '.join(names) or 'none'})"
        return True, "ok"

    def chat(self, messages: list[dict], tools: list[dict]) -> Reply:
        r = self.client.chat(model=self.name, messages=messages, tools=tools or None,
                             options={"temperature": 0, "seed": self.seed})
        calls = []
        for tc in (r.message.tool_calls or []):
            args = tc.function.arguments
            calls.append(ToolCall(tc.function.name, args if isinstance(args, dict) else json.loads(args or "{}")))
        return Reply(content=r.message.content or "", tool_calls=calls)


class ScriptedModel:
    """Replays replies in order; each reply is a Reply or a dict {"content": ..., "tool_calls": [(name, args)]}."""

    def __init__(self, replies: list):
        self.replies, self.seen = list(replies), []
        self.name = "scripted"

    def available(self) -> tuple[bool, str]:
        return True, "ok"

    def chat(self, messages: list[dict], tools: list[dict]) -> Reply:
        self.seen.append({"messages": list(messages), "tools": [t["function"]["name"] for t in tools]})
        if not self.replies:
            return Reply(content="")
        r = self.replies.pop(0)
        if isinstance(r, Reply):
            return r
        return Reply(content=r.get("content", ""), tool_calls=[ToolCall(n, a) for n, a in r.get("tool_calls", [])])
