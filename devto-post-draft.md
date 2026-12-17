<!-- DEV draft. Fill every [BRACKET] from the fresh DSN results JSON,
     screenshots and demo before publishing. Pre-fix trial numbers and
     mock estimates must never appear. Tag: #sentrychallenge (+ devchallenge
     from the template). Use the challenge submission template headings. -->

# My agent re-read the whole catalog on every turn. Sentry's Conversations view showed me the staircase.

Turn 7 of my store-support agent cost 4.9× the input tokens of turn 1 (13,704 vs 2,795, median of 3 runs),
and the user was only asking about a refund policy. The questions
stayed small the whole conversation. The prompts did not.

## What I Built

Storefront Scout is a small store-support agent in plain Python, no
framework. Four tools (catalog search, product lookup, currency
conversion, policy lookup) over a 36-product demo catalog. The model
is Qwen2.5-3B-Instruct (Q4_K_M, open weight), running locally through
llama.cpp at temperature 0 with max_tokens 512, so a run costs me nothing and anyone can
reproduce it.

The test conversation is scripted, 7 turns: a search, a product
detail, a USD to BDT conversion, a second search, a price comparison
that needs memory of turn 1, a request for a product that does not
exist, and a total plus refund-policy question. Every turn has answer
checks, so a fix that saves tokens by breaking answers gets caught.

The first version I wrote for this experiment kept every tool result
in conversation history verbatim, the way you do when you append to a
list and move on. By turn 7 the model was re-reading full product
records (description, features, changelog, FAQ) from turns 1 to 5 on
every single call.

## Demo

[DEMO_URL — 60–90s video: one conversation at labelled speedup,
Conversations list sorted by tokens, baseline vs fixed turn 7,
results table]

Code: https://github.com/marketersalam-ux/storefront-scout

## How I Traced My Agent with Sentry

Manual instrumentation with sentry-sdk 3.1, no framework integration
to lean on. One `gen_ai.invoke_agent` span per turn, a `gen_ai.chat`
span per model call carrying input/output messages and the model's
own usage counts, and a `gen_ai.execute_tool` span per tool call with
arguments and result. A conversation id ties the 7 turns together,
which is what makes the Conversations view tell the story.

```python
# store_agent/tracing.py (trimmed)
sentry_sdk.init(
    dsn=os.environ["SENTRY_DSN"],
    traces_sample_rate=1.0,
    data_collection={"gen_ai": {"inputs": True, "outputs": True}},
)
sentry_sdk.ai.set_conversation_id(conversation_id)
```

Two SDK 3.x notes that cost me a few minutes: there is no `op=`
kwarg on `start_span` (the operation goes in the `sentry.op`
attribute), and a short script should `flush()`, not `close()`, or
the last spans may never leave the process.

## What the Traces Showed

[SCREENSHOT: Conversations list sorted by total tokens, baseline and
fixed visible together]

Median input tokens per turn, 3 runs per mode:

| Mode | Turn 1 | Turn 2 | Turn 3 | Turn 4 | Turn 5 | Turn 6 | Turn 7 |
|---|---|---|---|---|---|---|---|
| baseline | 2,795 | 5,924 | 6,894 | 7,639 | 9,493 | 10,855 | 13,704 |
| fixed | 2,795 | 3,092 | 3,262 | 3,891 | 5,194 | 4,771 | 5,898 |
| compact | 1,574 | 2,042 | 2,424 | 2,702 | 3,204 | 3,405 | 3,920 |

The tokens were not in the system prompt and not in the answers.
They were stale tool results. [SCREENSHOT: baseline late-turn chat
span input showing pages of old product records, token count visible]

Turn 6 asks for product P99, which does not exist. The trace shows
the `execute_tool` span in error with `error.type =
product_not_found`, and the agent recovering with a straight answer
instead of inventing a product. [SCREENSHOT: turn-6 error span]

Latency followed the tokens: median conversation time fell from
881.73s (baseline) to 748.63s (fixed) to 318.31s (compact) on this
shared CPU VM. Treat the seconds as supporting evidence only; the
token counts are the headline.

## The fix

When a turn ends, its tool results are replaced in history by a
one-line receipt, generated deterministically with no extra model
call:

`[earlier search_catalog('...') returned: P01 Content Calendar OS $14.99; ...]`

The model keeps the ids, names and prices it needs for later turns
(the turn-5 comparison still passes its checks) and stops re-reading
changelogs. A third mode, compact, also shortens the tool results
themselves, as an ablation: it separates "stale results" from
"verbose results" instead of crediting one fix with both effects.

## Results

| Mode | Median latency | Model calls | Tool calls | Tool errors | Input tokens | Output tokens | Total tokens | vs baseline | Checks |
|---|---|---|---|---|---|---|---|---|---|
| baseline | 881.73s | 14 | 11 | [0, 1, 1] | 57,304 | 1,360 | 58,664 | +0.0% | 39/42 |
| fixed | 748.63s | 14 | 9 | [0, 0, 0] | 28,903 | 1,388 | 30,291 | -48.4% | 40/42 |
| compact | 318.31s | 14 | 7 | [1, 1, 1] | 19,271 | 712 | 19,983 | -65.9% | 36/42 |

My local model costs $0 to run. Translated at a hosted reference
price, gpt-6-luna list rates on OpenAI's pricing page checked
2026-12-17 ($0.10 per 1M input tokens, $0.50 per 1M output,
https://developers.openai.com/api/docs/pricing), one conversation
would cost about $0.0064 baseline, $0.0036 fixed and $0.0023
compact, or $6.41 vs $3.58 vs $2.28 per 1,000 conversations.
Different tokenizer, so read it as scale, not a bill.

What did not improve: answer quality is not solved. Checks passed
39/42 baseline, 40/42 fixed and only 36/42 compact; turn 7's refund
half kept failing (the model deflecting to "check the policy", and
compact once pricing the wrong second product). Within-turn search
results are still verbose, which is what the compact ablation
measures. One scripted conversation, one small local model,
temperature 0, max_tokens 512, latency on a shared CPU box.

## Traces and Screenshots

[SCREENSHOT: trace waterfall, invoke_agent → chat → execute_tool → chat]
[SCREENSHOT: fixed-mode same turn, receipts instead of records]
[SCREENSHOT: LLM Calls / Agents dashboard rollup]

## Bonus

Conversations did the heavy lifting here: one id across 7 turns, and
the aggregate token total per conversation is the whole argument in
one column. The broken tool call (P99) and the wasted tokens are the
same story from two angles.

## Reproduce it

```bash
git clone https://github.com/marketersalam-ux/storefront-scout && cd storefront-scout
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
# download Qwen2.5-3B-Instruct Q4_K_M GGUF into models/
export SENTRY_DSN='https://...@...ingest.sentry.io/...'
MODEL_PATH=models/qwen2.5-3b-instruct-q4_k_m.gguf \
  .venv/bin/python run_experiment.py --backend llamacpp --mode all --runs 3
```

No model handy? `--backend mock` runs the whole thing offline with
estimated token counts, clearly flagged. The catalog is a demo
catalog and the currency rate is a fixed demo rate, both labelled in
the repo.

[CLOSING — one or two sentences, the general lesson, no tidy moral.]
