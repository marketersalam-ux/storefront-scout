"""Sentry Agent Tracing instrumentation (manual, sentry-sdk 3.x).

Verified against sentry-sdk 3.1.0 on 2026-12-14:
- `start_span(name, attributes={...})` -- there is no `op=` kwarg in 3.x;
  the operation goes in the `sentry.op` attribute.
- `stream_gen_ai_spans` is not an init option in 3.x (gen_ai span streaming
  is the default); passing it raises TypeError.
- Conversation grouping: `sentry_sdk.ai.set_conversation_id(id)`.
- Error status: `span.status = SpanStatus.ERROR` from `sentry_sdk.traces`.

DSN comes from the SENTRY_DSN environment variable only. With no DSN set,
spans become no-ops and the agent runs exactly the same, so the experiment
is testable offline. Nothing here invents token counts: callers pass the
counts the model backend reported.
"""
from __future__ import annotations

import contextlib
import json
import os

AGENT_NAME = "Storefront Scout"

_sentry = None
_SpanStatus = None


def init_tracing() -> bool:
    """Initialise Sentry if SENTRY_DSN is set. Returns True if tracing is live."""
    global _sentry, _SpanStatus
    dsn = os.environ.get("SENTRY_DSN", "").strip()
    if not dsn:
        return False
    import sentry_sdk
    from sentry_sdk.traces import SpanStatus

    sentry_sdk.init(
        dsn=dsn,
        traces_sample_rate=1.0,
        environment=os.environ.get("SENTRY_ENVIRONMENT", "challenge"),
        release=os.environ.get("SENTRY_RELEASE") or None,
        data_collection={"gen_ai": {"inputs": True, "outputs": True}},
        debug=os.environ.get("SENTRY_DEBUG") == "1",
    )
    _sentry = sentry_sdk
    _SpanStatus = SpanStatus
    return True


def set_conversation_id(conversation_id: str) -> None:
    if _sentry is not None:
        _sentry.ai.set_conversation_id(conversation_id)


def flush(timeout: float = 15.0) -> None:
    """Flush pending spans. Use flush(), not close(): close() can stop the
    background sender before a short script's spans are delivered."""
    if _sentry is not None:
        _sentry.flush(timeout=timeout)


class _NoopSpan:
    status = "ok"

    def set_attribute(self, key, value):
        pass

    def set_attributes(self, attrs):
        pass


@contextlib.contextmanager
def span(name: str, op: str, attributes: dict | None = None):
    attrs = {"sentry.op": op, **(attributes or {})}
    if _sentry is None:
        yield _NoopSpan()
        return
    with _sentry.start_span(name=name, attributes=attrs) as s:
        yield s


def mark_error(s, error_type: str) -> None:
    if _SpanStatus is not None:
        s.status = _SpanStatus.ERROR
    else:
        s.status = "error"
    s.set_attribute("error.type", error_type)


def messages_attr(messages: list[dict]) -> str:
    """Convert internal messages to Sentry's {role, parts} JSON-string form."""
    out = []
    for m in messages:
        role = m["role"]
        if role == "system":
            continue  # system prompt travels in gen_ai.system_instructions
        parts = []
        if m.get("content"):
            parts.append({"type": "text", "content": str(m["content"])})
        for call in m.get("tool_calls") or []:
            parts.append({
                "type": "tool_call",
                "id": call.get("id", ""),
                "name": call["function"]["name"],
                "arguments": call["function"].get("arguments", {}),
            })
        if role == "tool":
            parts = [{
                "type": "tool_call_response",
                "id": m.get("tool_call_id", ""),
                "name": m.get("name", ""),
                "content": str(m.get("content", "")),
            }]
        out.append({"role": role, "parts": parts})
    return json.dumps(out)
