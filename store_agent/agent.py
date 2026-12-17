"""The agent loop, in three history-handling modes.

- baseline: every message, including full tool results, stays in history
  forever. This is what a first version does when you append to a list.
- fixed: identical within a turn, but once a turn ends, its tool results
  are replaced in history by a one-line receipt (tools.receipt_for).
  No extra model call, no summariser: the receipt is deterministic.
- compact: fixed, plus tools return short product cards instead of full
  records. An ablation, so the post can separate "stale results" from
  "verbose results" instead of crediting one fix with both.

One invoke_agent span per turn, one chat span per model call (closed
before tools run, so model latency never includes tool time), one
execute_tool span per tool call. All turns share a conversation id, so
Sentry's Conversations view groups the whole multi-turn session.
"""
from __future__ import annotations

import json
import time
import uuid

from . import tracing
from .conversation import SYSTEM_PROMPT, TURNS, score_answer
from .tools import TOOL_SCHEMAS, receipt_for, run_tool

MODES = ("baseline", "fixed", "compact")
MAX_STEPS_PER_TURN = 4


class StoreAgent:
    def __init__(self, model, mode: str = "baseline"):
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        self.model = model
        self.mode = mode
        self.compact_tools = mode == "compact"
        self.messages: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}]
        self._receipts: dict[int, str] = {}  # id(tool message) -> receipt
        self.conversation_id = f"conv_{uuid.uuid4().hex[:16]}"

    def run_conversation(self, turns=TURNS) -> dict:
        tracing.set_conversation_id(self.conversation_id)
        started = time.perf_counter()
        turn_results = [self.run_turn(i + 1, t) for i, t in enumerate(turns)]
        totals = {
            "latency_s": round(time.perf_counter() - started, 3),
            "model_calls": sum(t["model_calls"] for t in turn_results),
            "tool_calls": sum(t["tool_calls"] for t in turn_results),
            "tool_errors": sum(t["tool_errors"] for t in turn_results),
            "input_tokens": sum(t["input_tokens"] for t in turn_results),
            "output_tokens": sum(t["output_tokens"] for t in turn_results),
            "checks_passed": sum(t["checks"]["groups_passed"] for t in turn_results),
            "checks_total": sum(t["checks"]["groups_total"] for t in turn_results),
            "turns_passed": sum(1 for t in turn_results if t["checks"]["passed"]),
        }
        totals["total_tokens"] = totals["input_tokens"] + totals["output_tokens"]
        return {
            "mode": self.mode,
            "backend": self.model.provider,
            "model": self.model.name,
            "conversation_id": self.conversation_id,
            "tokens_estimated": any(t["tokens_estimated"] for t in turn_results),
            "turns": turn_results,
            "totals": totals,
        }

    def run_turn(self, turn_no: int, turn: dict) -> dict:
        self.messages.append({"role": "user", "content": turn["user"]})
        turn_start_index = len(self.messages) - 1
        started = time.perf_counter()
        stats = {"model_calls": 0, "tool_calls": 0, "tool_errors": 0,
                 "input_tokens": 0, "output_tokens": 0, "tokens_estimated": False}
        answer = ""

        with tracing.span(
            name=f"invoke_agent {tracing.AGENT_NAME}",
            op="gen_ai.invoke_agent",
            attributes={
                "gen_ai.operation.name": "invoke_agent",
                "gen_ai.agent.name": tracing.AGENT_NAME,
                "gen_ai.conversation.id": self.conversation_id,
                "gen_ai.system_instructions": SYSTEM_PROMPT,
                "gen_ai.tool.definitions": json.dumps(TOOL_SCHEMAS),
                "gen_ai.input.messages": tracing.messages_attr(
                    [{"role": "user", "content": turn["user"]}]),
                "store_agent.mode": self.mode,
                "store_agent.turn": turn_no,
            },
        ) as agent_span:
            for _step in range(MAX_STEPS_PER_TURN):
                reply = self._model_call(stats)
                if not reply.tool_calls:
                    answer = reply.content
                    self.messages.append({"role": "assistant", "content": answer})
                    break
                self.messages.append({
                    "role": "assistant",
                    "content": reply.content or "",
                    "tool_calls": [{
                        "id": c.id, "type": "function",
                        "function": {"name": c.name, "arguments": c.arguments},
                    } for c in reply.tool_calls],
                })
                for call in reply.tool_calls:
                    self._tool_call(call, stats)
            else:
                answer = answer or "(agent hit the step limit without answering)"
                agent_span.set_attribute("store_agent.step_limit_hit", True)

            agent_span.set_attributes({
                "gen_ai.output.messages": tracing.messages_attr(
                    [{"role": "assistant", "content": answer}]),
                # Turn totals under our own namespace, not gen_ai.usage.*:
                # those belong on chat spans, and duplicating them here
                # risks double-counting in conversation aggregates.
                "store_agent.input_tokens": stats["input_tokens"],
                "store_agent.output_tokens": stats["output_tokens"],
                "store_agent.tool_calls": stats["tool_calls"],
                "store_agent.tool_errors": stats["tool_errors"],
            })

        if self.mode in ("fixed", "compact"):
            self._evict_tool_results(turn_start_index)

        return {
            "turn": turn_no,
            "user": turn["user"],
            "answer": answer,
            "latency_s": round(time.perf_counter() - started, 3),
            "checks": score_answer(answer, turn["checks"]),
            **stats,
        }

    def _model_call(self, stats: dict):
        with tracing.span(
            name=f"chat {self.model.name}",
            op="gen_ai.chat",
            attributes={
                "gen_ai.operation.name": "chat",
                "gen_ai.provider.name": self.model.provider,
                "gen_ai.request.model": self.model.name,
                "gen_ai.agent.name": tracing.AGENT_NAME,
                "gen_ai.conversation.id": self.conversation_id,
                "gen_ai.system_instructions": SYSTEM_PROMPT,
                "gen_ai.tool.definitions": json.dumps(TOOL_SCHEMAS),
                "gen_ai.input.messages": tracing.messages_attr(self.messages),
                "gen_ai.request.temperature": 0,
                "store_agent.mode": self.mode,
                "store_agent.history_messages": len(self.messages),
                "store_agent.history_chars": len(json.dumps(self.messages)),
            },
        ) as chat_span:
            reply = self.model.chat(self.messages, TOOL_SCHEMAS)
            out_parts = []
            if reply.content:
                out_parts.append({"type": "text", "content": reply.content})
            for c in reply.tool_calls:
                out_parts.append({"type": "tool_call", "id": c.id,
                                  "name": c.name, "arguments": c.arguments})
            chat_span.set_attributes({
                "gen_ai.response.model": reply.model or self.model.name,
                "gen_ai.output.messages": json.dumps(
                    [{"role": "assistant", "parts": out_parts}]),
                "gen_ai.response.finish_reasons": json.dumps([reply.finish_reason]),
                "gen_ai.usage.input_tokens": reply.input_tokens,
                "gen_ai.usage.output_tokens": reply.output_tokens,
                "gen_ai.usage.total_tokens": reply.input_tokens + reply.output_tokens,
            })
        stats["model_calls"] += 1
        stats["input_tokens"] += reply.input_tokens
        stats["output_tokens"] += reply.output_tokens
        stats["tokens_estimated"] = stats["tokens_estimated"] or reply.tokens_estimated
        return reply

    def _tool_call(self, call, stats: dict) -> None:
        with tracing.span(
            name=f"execute_tool {call.name}",
            op="gen_ai.execute_tool",
            attributes={
                "gen_ai.operation.name": "execute_tool",
                "gen_ai.agent.name": tracing.AGENT_NAME,
                "gen_ai.conversation.id": self.conversation_id,
                "gen_ai.tool.name": call.name,
                "gen_ai.tool.call.arguments": json.dumps(call.arguments),
                "store_agent.mode": self.mode,
            },
        ) as tool_span:
            try:
                result = run_tool(call.name, call.arguments, compact=self.compact_tools)
                content = json.dumps(result)
                tool_span.set_attribute("gen_ai.tool.call.result", content)
            except Exception as exc:  # tool errors are data for the agent
                error_type = getattr(exc, "error_type", type(exc).__name__)
                tracing.mark_error(tool_span, error_type)
                result = {"error": error_type, "message": str(exc)}
                content = json.dumps(result)
                tool_span.set_attribute("gen_ai.tool.call.result", content)
                stats["tool_errors"] += 1
            tool_span.set_attribute("store_agent.result_chars", len(content))
        stats["tool_calls"] += 1
        msg = {"role": "tool", "name": call.name,
               "tool_call_id": call.id, "content": content}
        self.messages.append(msg)
        self._receipts[id(msg)] = (
            receipt_for(call.name, result) if "error" not in result
            else f"[earlier {call.name} failed: {result['message']}]")

    def _evict_tool_results(self, turn_start_index: int) -> None:
        """Replace this turn's tool results in history with one-line receipts.

        The assistant's tool_call messages stay (they are small, and some
        chat templates require the call/result pairing); only the bulky
        result content shrinks.
        """
        for m in self.messages[turn_start_index:]:
            if m["role"] == "tool" and id(m) in self._receipts:
                m["content"] = self._receipts.pop(id(m))
