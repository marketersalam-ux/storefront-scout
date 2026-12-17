# Storefront Scout — tracing a multi-turn agent with Sentry

A small store-support agent (plain Python, no framework) that answers a
scripted 7-turn conversation over a 36-product demo catalog, instrumented
by hand with Sentry Agent Tracing. It exists to measure one thing: what
happens to token usage when every tool result stays in conversation
history forever, versus replacing each turn's tool results with a
one-line receipt once the turn ends.

Modes: `baseline` (keep everything), `fixed` (receipts), `compact`
(receipts + short product cards from tools, as an ablation).

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# No model, no Sentry — deterministic mock, estimated token counts:
.venv/bin/python run_experiment.py --backend mock --mode all --runs 3

# Real model via Ollama (open-weight), with Sentry tracing:
ollama pull qwen2.5:3b
export SENTRY_DSN='https://...@...ingest.sentry.io/...'
.venv/bin/python run_experiment.py --backend ollama --mode all --runs 5

# Tables for a write-up:
.venv/bin/python report.py results/<results-file>.json
```

`SENTRY_DSN` is read from the environment only. Without it, tracing is a
no-op and the agent behaves identically. The mock backend's token counts
are character-based estimates and are flagged `tokens_estimated` in
every results file; measured numbers come from the Ollama/llama.cpp
backends, which report the model's own token counts.

## Layout

- `store_agent/agent.py` — agent loop + span creation, three modes
- `store_agent/tracing.py` — Sentry manual instrumentation (SDK 3.x)
- `store_agent/tools.py` — catalog search, product lookup, currency
  conversion, policy lookup, and the receipt builder
- `store_agent/conversation.py` — the 7 scripted turns and answer checks
- `store_agent/model.py` — Ollama / llama.cpp / mock backends
- `data/` — demo catalog, fixed demo currency rates, store policies
- `PLAN.md` / `research.md` — experiment design and tracing notes

Tests (offline): `.venv/bin/python tests/test_agent.py`
