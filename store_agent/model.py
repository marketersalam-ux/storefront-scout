"""Model backends.

- OllamaModel: open-weight model served by a local Ollama. Token counts are
  Ollama's own prompt_eval_count / eval_count. This is the backend the
  published numbers must come from.
- LlamaCppModel: same idea via llama-cpp-python and a GGUF file
  (MODEL_PATH env). Usage counts come from the completion response.
- MockModel: deterministic stand-in for tests and offline demos. It plans
  the same tool calls a competent model would for the scripted conversation
  and composes answers from real tool results, but its token counts are
  character-based ESTIMATES (tokens_estimated=True in every result file).
  Mock numbers must never be published as measured model usage.
"""
from __future__ import annotations

import json
import math
import os
import urllib.request
from dataclasses import dataclass, field


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict


@dataclass
class Reply:
    content: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    tokens_estimated: bool = False
    finish_reason: str = "stop"
    model: str = ""


def _estimate_tokens(messages: list[dict], tools: list[dict]) -> int:
    chars = len(json.dumps(messages)) + len(json.dumps(tools))
    return math.ceil(chars / 4)


class MockModel:
    """Rule-based planner for the scripted conversation (see conversation.py)."""
    name = "mock-deterministic"
    provider = "mock"

    def __init__(self):
        self._call_seq = 0

    def reset(self):
        self._call_seq = 0

    def chat(self, messages: list[dict], tools: list[dict]) -> Reply:
        est_in = _estimate_tokens(messages, tools)
        last_user = next((m["content"] for m in reversed(messages)
                          if m["role"] == "user"), "")
        # Tool results produced since the last user message:
        tail = messages[messages.index(
            next(m for m in reversed(messages) if m["role"] == "user")) + 1:]
        tool_results = [m for m in tail if m["role"] == "tool"]

        if not tool_results:
            planned = self._plan(last_user)
            if planned:
                self._call_seq += 1
                call = ToolCall(id=f"call_{self._call_seq}",
                                name=planned[0], arguments=planned[1])
                return Reply(content="", tool_calls=[call],
                             input_tokens=est_in, output_tokens=24,
                             tokens_estimated=True, finish_reason="tool_calls",
                             model=self.name)
        answer = self._answer(last_user, tool_results, messages)
        return Reply(content=answer, input_tokens=est_in,
                     output_tokens=math.ceil(len(answer) / 4),
                     tokens_estimated=True, model=self.name)

    @staticmethod
    def _plan(user: str):
        u = user.lower()
        # Most specific first: later turns mention earlier products by name.
        if "refund" in u or "total" in u:
            return "check_policy", {"topic": "refund"}
        if "compare" in u:
            return "get_product", {"product_id": "P02"}
        if "what's included" in u or "what is included" in u:
            return "get_product", {"product_id": "P01"}
        if "p99" in u:
            return "get_product", {"product_id": "P99"}
        if "bdt" in u or "taka" in u:
            return "convert_currency", {"amount": 14.99, "from_currency": "USD",
                                        "to_currency": "BDT"}
        if "python interview" in u:
            return "search_catalog", {"query": "python interview prep"}
        if "content calendar" in u or "youtube channel" in u:
            return "search_catalog", {"query": "content calendar notion youtube",
                                      "max_price_usd": 20}
        return None

    @staticmethod
    def _answer(user: str, tool_results: list[dict], messages: list[dict]) -> str:
        u = user.lower()
        results = []
        for m in tool_results:
            try:
                results.append((m.get("name", ""), json.loads(m["content"])))
            except (ValueError, TypeError):
                results.append((m.get("name", ""), {"raw": m["content"]}))
        name, data = results[-1] if results else ("", {})

        if isinstance(data, dict) and data.get("error"):
            return ("I checked, and there is no product P99 in the catalog, so "
                    "your friend may have the code wrong. Tell me what it was "
                    "for and I will search for the closest match.")
        if name == "search_catalog":
            lines = [f"- {r['id']} {r['name']} (${r['price_usd']:.2f})"
                     for r in data["results"][:3]]
            return "Here is what matches:\n" + "\n".join(lines)
        if name == "get_product" and "compare" in u:
            return (f"{data['name']} is ${data['price_usd']:.2f}. The Content "
                    f"Calendar OS from earlier is $14.99, so the interview pack "
                    f"costs $5.00 more.")
        if name == "get_product":
            inc = "; ".join(data.get("includes", []))
            return (f"{data['name']} (${data['price_usd']:.2f}) includes: {inc}.")
        if name == "convert_currency":
            return (f"${data['amount']:.2f} is about {data['converted']:.2f} BDT "
                    f"at the store's demo rate of {data['rate']} BDT per USD.")
        if name == "check_policy":
            return (f"Both together come to $34.98 ($14.99 + $19.99). "
                    f"Refund policy: {data['policy']}")
        return "Here is what I found."


class OllamaModel:
    provider = "ollama"

    def __init__(self, model: str | None = None, host: str | None = None):
        self.name = model or os.environ.get("OLLAMA_MODEL", "qwen2.5:3b")
        self.host = (host or os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")).rstrip("/")

    def chat(self, messages: list[dict], tools: list[dict]) -> Reply:
        body = json.dumps({
            "model": self.name,
            "messages": messages,
            "tools": tools,
            "stream": False,
            "options": {"temperature": 0, "seed": 42, "num_ctx": 16384},
        }).encode()
        req = urllib.request.Request(
            f"{self.host}/api/chat", data=body,
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as resp:
            data = json.loads(resp.read())
        msg = data.get("message", {})
        calls = []
        for i, c in enumerate(msg.get("tool_calls") or []):
            fn = c.get("function", {})
            args = fn.get("arguments") or {}
            if isinstance(args, str):
                args = json.loads(args)
            calls.append(ToolCall(id=c.get("id") or f"call_{i}",
                                  name=fn.get("name", ""), arguments=args))
        return Reply(
            content=msg.get("content", "") or "",
            tool_calls=calls,
            input_tokens=data.get("prompt_eval_count", 0),
            output_tokens=data.get("eval_count", 0),
            tokens_estimated=False,
            finish_reason="tool_calls" if calls else data.get("done_reason", "stop"),
            model=data.get("model", self.name),
        )


class LlamaCppModel:
    provider = "llama.cpp"

    def __init__(self, model_path: str | None = None):
        from llama_cpp import Llama  # optional dependency
        self.path = model_path or os.environ["MODEL_PATH"]
        self.name = os.environ.get("MODEL_NAME", os.path.basename(self.path))
        # Default (model's own) chat template: Qwen2.5 emits <tool_call>
        # blocks, parsed in chat() below. chatml-function-calling was
        # tested and dropped the tool definitions from the prompt.
        self._llm = Llama(model_path=self.path, n_ctx=16384, n_threads=4,
                          verbose=False)

    def chat(self, messages: list[dict], tools: list[dict]) -> Reply:
        out = self._llm.create_chat_completion(
            messages=messages, tools=tools, temperature=0, seed=42,
            max_tokens=512)
        choice = out["choices"][0]
        msg = choice["message"]
        calls = []
        for c in msg.get("tool_calls") or []:
            fn = c["function"]
            args = fn.get("arguments") or {}
            if isinstance(args, str):
                args = json.loads(args)
            calls.append(ToolCall(id=c.get("id", ""), name=fn["name"], arguments=args))
        if not calls and msg.get("content"):
            # Some GGUF chat templates emit tool calls as <tool_call> text
            # blocks instead of structured calls; parse them rather than
            # treating the turn as a final answer.
            import re
            for i, block in enumerate(re.findall(
                    r"<tool_call>\s*(\{.*?\})\s*</tool_call>",
                    msg["content"], re.DOTALL)):
                parsed = None
                # Qwen2.5 sometimes emits a doubled opening brace
                # ({{"name": ...}}); try the obvious repairs.
                for candidate in (block, block[1:], block[1:] + "}",
                                  block.replace("{{", "{").replace("}}", "}")):
                    try:
                        parsed = json.loads(candidate)
                        break
                    except ValueError:
                        continue
                if not isinstance(parsed, dict) or "name" not in parsed:
                    continue
                calls.append(ToolCall(id=f"call_{i}", name=parsed["name"],
                                      arguments=parsed.get("arguments", {})))
            if calls:
                msg = {**msg, "content": ""}
        usage = out.get("usage", {})
        return Reply(
            content=msg.get("content") or "",
            tool_calls=calls,
            input_tokens=usage.get("prompt_tokens", 0),
            output_tokens=usage.get("completion_tokens", 0),
            tokens_estimated=False,
            finish_reason=choice.get("finish_reason", "stop"),
            model=self.name,
        )


def make_model(backend: str):
    if backend == "mock":
        return MockModel()
    if backend == "ollama":
        return OllamaModel()
    if backend == "llamacpp":
        return LlamaCppModel()
    raise ValueError(f"Unknown backend {backend!r} (mock|ollama|llamacpp)")
