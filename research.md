# Sentry Agent Tracing — research notes (2026-12-14)

## Challenge facts

- Sentry Agent Tracing Challenge on DEV, runs Dec 9–27 2026; entry period
  ends **Dec 27, 2026, 11:59 PM PST**. Three winners, $1,000 each + DEV++
  + badge. One entry per person/team (teams up to 4), 18+.
- Post must cover: how the agent performs (latency, tokens, cost), what
  went wrong, how it was fixed. Must send agent traces to Sentry (model
  calls, tool calls, token usage), include traces + Sentry screenshots,
  and include a demo (video or working link). Tag `#sentrychallenge`.
- Bonus points: using Conversations, finding broken tool calls, spotting
  wasted tokens. Open-weight models / open-source harnesses "fit well".
- Source: https://dev.to/challenges/sentry-2026-12-02

## Span model (manual instrumentation)

Official manual-instrumentation guide (JS flavour fetched; attribute
conventions are cross-SDK):
https://docs.sentry.io/platforms/javascript/guides/react-router/agent-tracing/manual-instrumentation/
(last updated Nov 4, 2026; fetched 2026-12-14)

- Nesting: `gen_ai.invoke_agent` (one per agent run/turn) parents
  `gen_ai.chat` (one per model call) and `gen_ai.execute_tool` (one per
  tool call). Chat and tool spans are siblings: end the chat span before
  running the tool so model latency excludes tool time.
- Span name = `"{operation} {subject}"`: `invoke_agent Storefront Scout`,
  `chat qwen2.5:3b`, `execute_tool search_catalog`.
- Set at span start: `gen_ai.operation.name` (required),
  `gen_ai.provider.name`, `gen_ai.request.model` (raw provider string),
  `gen_ai.agent.name` / `gen_ai.tool.name`.
- Chat span after the call: `gen_ai.response.model`,
  `gen_ai.output.messages`, `gen_ai.response.finish_reasons` (JSON string),
  `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`,
  `gen_ai.usage.total_tokens`.
- Messages format: JSON-stringified `[{role, parts: [{type, content}]}]`;
  part types `text`, `reasoning`, `tool_call`, `tool_call_response`
  (tool_call / tool_call_response linked by shared `id`). System prompt
  goes in `gen_ai.system_instructions`, not in input messages.
  Conversation title is derived from the first user message.
- Tool span: `gen_ai.tool.name`, `gen_ai.tool.call.arguments` (JSON
  string), `gen_ai.tool.call.result`. On failure set span status ERROR +
  `error.type` (low-cardinality code); that populates the Tool Errors widget.
- Complex attribute values must be JSON strings; attributes are primitives.

## Python SDK 3.1.0 — verified locally, not just from docs

Installed `sentry-sdk==3.1.0` in `.venv` and exercised it (2026-12-14):

- `sentry_sdk.start_span(name, attributes={...})` — **no `op=` kwarg in
  3.x** (raises TypeError). The operation goes in the `sentry.op`
  attribute: `attributes={"sentry.op": "gen_ai.chat", ...}`. Older 2.x
  examples with `op=` will break on 3.1.
- `stream_gen_ai_spans=True` is **not** an init option in 3.1 (TypeError:
  Unknown option). Gen-AI span streaming is default behaviour in 3.x.
  (In 2.x it existed from 2.60, default-on from 2.64.)
- `data_collection={"gen_ai": {"inputs": True, "outputs": True}}` is
  accepted in 3.1 and records prompts/outputs. (Pre-3.0 this was
  `send_default_pii=True` / integration `include_prompts`.)
- Conversation id: `sentry_sdk.ai.set_conversation_id("conv_...")`.
  Short opaque id, alphanumeric + `-`/`_` only — it becomes a URL path
  segment in Sentry, so a slash breaks Conversations for that session.
- Error status: `from sentry_sdk.traces import SpanStatus`;
  `span.status = SpanStatus.ERROR`.
- `sentry_sdk.flush(timeout=...)` at exit. Do not rely on `close()`:
  a Dec 13 entry reported spans lost ~2/3 of runs because close() stops
  the background sender without waiting.
  https://dev.to/magdy_mahmoudmagdy_8a276/my-local-agent-answered-questions-nobody-asked-sentry-traces-showed-me-why-bmg
- Auto-instrumentation exists for OpenAI/Anthropic/Google GenAI/Pydantic
  AI etc. (integrations auto-enable when the package is installed), but a
  hand-rolled Ollama/llama.cpp loop needs manual spans — which is what we
  do, and it is also the more instructive story for the post.
  Python integration docs e.g.
  https://docs.sentry.io/platforms/python/agent-tracing/pydantic-ai/

## Tokens and cost

- Sentry derives model cost from model name + token totals. Pass the raw
  provider model string so pricing can resolve. For a local open-weight
  model there may be no priced entry: expect $0/unknown cost in the UI.
  The post should therefore lead with tokens + latency and translate to
  money at an explicitly cited hosted-model reference price (see PLAN.md),
  not pretend the local run cost money.
- Cached/reasoning tokens are **subsets** of the totals:
  `gen_ai.usage.input_tokens` already includes
  `gen_ai.usage.cache_read.input_tokens`; output includes
  `gen_ai.usage.reasoning.output_tokens`. Reporting a subset larger than
  its total produces negative costs in the dashboard. We report neither
  subset (Ollama/llama.cpp do not expose them), which is safe.
- Custom costs are supported if the provider reports them (docs link
  "Send Custom Costs" from the manual-instrumentation page); not needed here.

## Conversations

- Groups spans by `gen_ai.conversation.id` into a chat-style timeline.
  A conversation can span multiple traces (our design: one trace per turn,
  same conversation id) and one trace can hold several conversations.
- Prerequisites: tracing on (`traces_sample_rate > 0`; use 1.0 for the
  experiment), gen-AI span streaming (default in SDK 3.x), input/output
  capture on, conversation id set.
- UI: Explore → Agents, with Conversations / Traces / LLM Calls tabs.
  Conversations can be sorted/filtered by conversation totals:
  `conversation.totalCost`, `totalTokens`, `inputTokens`, `outputTokens`,
  `toolCalls`, `errors`, `messages`, `duration`.
  https://sentry.io/changelog/agent-conversation-sorting-and-filters-by-cost-tokens-and-tool-calls/
- That aggregate sort is our money screenshot: baseline vs fixed
  conversations side by side, sorted by totalTokens.

## Free plan

- Developer plan: free, 1 user, 5,000 errors/month, **5 million
  spans/month**, 50 replays, 5 GB logs, 30-day lookback. Quota overage on
  Developer = events dropped, not billed. Our experiment (tens of
  conversations × ~25 spans) is nowhere near the span cap.
- Sources (third-party pricing write-ups checked against Sentry's pricing
  page, Dec 2026): https://fixter.dev/blog/sentry-pricing and
  https://maple.dev/guides/sentry-pricing/ — re-verify on sentry.io/pricing
  at signup; do not quote these numbers in the post without that check.

## What existing entries already did (avoid repeating)

Field scan 2026-12-14 via DEV trend/tag pages:
https://dev.to/t/sentrychallenge and
https://dev.to/trending/sentry-ai-agent-tracing-challenge

Already taken, among others: duplicate/repeated model calls and dedup
(Dec 12, ONNX), re-asking the same API, 26 model calls for 3 tasks,
tool-failure storms (85.1% / 73% silent failures, 40 failed calls per
question), single-run tool-output bloat ("choked on its own tool output",
25,000 chars of HTML sent three times, 160k tokens for one question,
32x tokens), retry storms / retry fix making it slower, parallelisation
("slept through 76% of every run"), handoff token bloat, hidden reasoning
share, chat template dropping tools, stale tool schema, invented quotes,
wrong answers with green traces (return policy, typhoon verdicts),
warehouse triage loops, dependency/vulnerability scout, repo scout,
arXiv bilingual agent, support-agent failures.

Gap we are taking: **multi-turn conversation history** — stale tool
results from earlier turns being re-sent on every later turn, measured
through the Conversations view. No title in the scan covers conversation
memory / history accumulation. It also hits all three bonus criteria in
one design (Conversations as the core evidence, one broken tool call in
the script, wasted tokens as the headline number).

Representative entries read for span conventions:
- https://dev.to/zidanpratama_kin/my-agent-said-0-vulnerabilities-sentrys-trace-showed-42-debugging-a-tool-calling-agent-with-mac
  (manual spans, `sentry_sdk.ai.set_conversation_id()`, Explore → Agents)
- https://dev.to/mohit_babel_7cb37351fffde/my-3b-agent-crashed-looped-and-forgot-the-candy-canes-five-sentry-traces-to-a-right-answer-3hoj
  (Qwen2.5-3B GGUF via llama.cpp on 2 cores, hand-written spans)
- https://dev.to/ming_xuan_301b4482dcf3650/my-side-hustle-radar-agent-choked-on-its-own-tool-output-what-sentry-agent-tracing-showed-2p95
  (single-run tool-output trimming — closest neighbour; ours is across turns)
