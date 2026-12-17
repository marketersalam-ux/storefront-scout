# Sentry Agent Tracing Challenge — plan

Deadline: **Dec 27, 2026, 11:59 PM PST** (= Dec 28, 1:59 PM Dhaka).
One entry, tag `#sentrychallenge`, post on DEV as @aheadkit.
Workspace: `~/workspace/challenges/sentry-2026-12/`

## The experiment in one paragraph

A store-support agent ("Storefront Scout") answers a scripted 7-turn
conversation over a 36-product digital-goods catalog: search, product
detail, USD→BDT conversion, a second search, a price comparison that
needs memory of turn 1, a request for a product that does not exist
(broken tool call), and a total + refund-policy question. In the
**baseline** mode every tool result stays in conversation history
verbatim, the way a first version does when you append to a list — so by
turn 7 the model is re-reading full product records (description,
features, changelog, FAQ) from turns 1–5 on every single call. In the
**fixed** mode the only change is history handling: when a turn ends,
its tool results are replaced by a one-line receipt
(`[earlier search_catalog('...') returned: P01 Content Calendar OS $14.99; ...]`)
generated deterministically, with no extra model call. A third
**compact** mode (fixed + tools return short product cards) is an
ablation so the post can separate "stale results" from "verbose
results" instead of crediting one fix with both effects. Same user
turns, same tools, same model, temperature 0, N runs per mode, median
reported. Answer checks per turn guard against a fix that saves tokens
by breaking answers.

Why this can win:

- **Originality**: the Dec 9–13 field is full of single-run stories
  (duplicate calls, tool-failure storms, one huge tool output, retries,
  parallelisation). Nobody in the scan measured multi-turn history
  accumulation. See research.md for the list.
- **All three bonuses in one design**: Conversations is the core
  evidence (one trace per turn, one conversation id, aggregate token
  totals per conversation), turn 6 is a genuine broken tool call with an
  error span, and wasted tokens is the headline.
- **Crisp before/after**: per-turn input tokens form a staircase in
  baseline and stay flat in fixed. One chart, one screenshot pair.
- **Honest method**: one variable changed between baseline and fixed;
  compact mode shows we checked the obvious alternative explanation.
  Catalog is a demo catalog and the post says so; the currency rate is a
  labelled fixed demo rate; local model cost is $0 and money is only
  discussed at a cited reference price.
- **AheadKit lane**: a digital-products store assistant is Salam's
  actual business context, and the BDT turn is a real detail, not
  decoration.

Real-model trial (2026-12-14, llama.cpp, Qwen2.5-3B-Instruct Q4_K_M,
1 run/mode, no Sentry DSN, results/llamacpp-trial-1run.json): baseline
45,695 input / 1,289 output tokens, 536s, checks 12/14; fixed 23,305 /
1,275, 530s, checks 12/14, total tokens −47.7%; compact 17,358 / 765,
269s, checks 13/14, −61.4%. Per-turn input tokens: baseline
[2627, 5938, 6872, 3560, 8150, 9121, 9427], fixed
[2627, 3106, 3264, 1715, 4147, 4087, 4359]. The trial also exposed real
small-model behaviour, since fixed in prompt/script and to be re-run
fresh with the DSN: turn 4 originally got no search call in any mode
(model claimed no such product), turn 7 in baseline/fixed narrated
using check_policy instead of calling it, and baseline turn 6 searched
for P99 (no error span) while fixed/compact called get_product and hit
the error. Latency on this VM is ~9 min/conversation, so 5 runs/mode
is roughly 1.9 hours here; use 3 runs/mode or a faster machine, and
keep tokens as the headline.

Mock-backend smoke numbers (ESTIMATED tokens, chars/4 — never publish):
baseline 43,301 input tokens/conversation, fixed 17,354 (−59.4% total),
compact 15,202 (−64.3%); per-turn input 2,576 → 8,422 baseline vs
2,576 → 3,073 fixed; checks 70/70 in all modes (5 runs each,
results/mock-5runs.json). Real-model numbers will
differ; the shape is what the design predicts.

## What's built

```
store_agent/catalog.py       36-product demo catalog (P01/P02 hand-written)
store_agent/tools.py         search_catalog / get_product / convert_currency /
                             check_policy + receipt_for()
store_agent/model.py         OllamaModel / LlamaCppModel / MockModel
store_agent/tracing.py       Sentry manual instrumentation (SDK 3.1 verified)
store_agent/conversation.py  system prompt + 7 scripted turns + answer checks
store_agent/agent.py         loop, 3 modes, spans per turn/call/tool
run_experiment.py            N runs per mode -> results/*.json + summary
report.py                    results JSON -> markdown tables for the post
data/catalog.json, rates.json, policies.json
tests/test_agent.py          offline tests (mock, no DSN) — passing
research.md                  docs/pricing/field-scan notes with sources
```

Verified 2026-12-14: tests pass; mock run all modes ×3; dummy-DSN run
exits clean with tracing live; SDK 3.1 API quirks documented in
research.md (no `op=` kwarg, no `stream_gen_ai_spans` option).

## Run protocol when the DSN arrives

1. Parent creates Sentry account (free Developer plan), creates a
   **Python** project, copies the DSN. Do not paste the DSN into chat
   files, the repo, or the post. It lives only in the shell env:
   `export SENTRY_DSN='...'`
2. Pick the model backend (see "Model" below), warm it up with one
   throwaway call so model-load time never pollutes a measured run.
3. Smoke test, 1 run, debug on:
   `SENTRY_DEBUG=1 .venv/bin/python run_experiment.py --backend ollama --mode baseline --runs 1`
   Wait ~1 minute, then in Sentry: Explore → Agents → Conversations.
   Confirm: one conversation, 7 turns, chat + tool spans nested under
   invoke_agent, token counts on chat spans, turn 6 tool span in error.
   If the conversation is missing, check the debug output for send
   failures before running anything else. Do not burn the real runs
   until the smoke conversation is visible.
4. Real runs (environment tag keeps them separable from smoke):
   `SENTRY_ENVIRONMENT=challenge .venv/bin/python run_experiment.py --backend ollama --mode all --runs 5`
   15 conversations × 7 turns. At local-model speed budget roughly
   30–90 minutes total; run baseline/fixed/compact interleaved by the
   script's mode order is fine, but if the machine is shared, note it —
   latency is the noisiest number and the post should say so.
5. Sanity-read the results JSON before believing it: checks per mode,
   tool errors = 1/run, any step-limit hits, any turn where the model
   skipped a tool. If the model misbehaves on a turn (no tool call,
   wrong product), that is data, not a reason to silently re-run until
   pretty — either report medians as-is or fix the prompt and re-run
   **all** modes. Never cherry-pick runs.
6. `report.py results/<file>.json` for the tables. Add reference-cost
   flags only with a price verified that day from the provider's own
   pricing page, and cite it in the post.
7. Take screenshots (list below), record the demo, write the post from
   the outline, publish with `#sentrychallenge` plus the challenge
   submission template from the challenge page.

## Model

Preferred: **Qwen2.5-3B-Instruct** (open weight), temperature 0, seed
42, `num_ctx`/`n_ctx` 16384 (baseline turn-7 input is ~8–9k tokens;
a smaller context would truncate history and confound the result —
if truncation ever happens, that itself must be reported).
Backends, in order:

1. **Ollama** (`--backend ollama`, `OLLAMA_MODEL=qwen2.5:3b`): cleanest
   token counts (`prompt_eval_count`/`eval_count`), easy for readers to
   reproduce. Needs Ollama installed + model pulled (~1.9 GB).
2. **llama.cpp** (`--backend llamacpp`, `MODEL_PATH=...gguf`): no daemon,
   usage counts from the completion response. Tool-calling template
   behaviour must be smoke-tested; if the model emits tool calls as
   plain text, fall back to Ollama.
3. **Mock** (`--backend mock`): tests/demo only. Token counts are
   estimates and are flagged as such in every output file. A post built
   on mock numbers would be fabrication; do not do it.

If 3B is too slow or tool-calling is unreliable, drop to
`qwen2.5:1.5b` and say so in the post — a smaller model that actually
calls tools beats a bigger one that narrates. Whatever model is used,
name it exactly in the post and keep it identical across modes.

## Screenshots needed from Sentry UI

Take at a window size where text is legible in the post; crop browser
chrome; keep conversation ids visible (they prove the runs are real).

1. **Conversations list** sorted by total tokens, baseline and fixed
   conversations visible together (the money shot). Filter
   environment=challenge.
2. **Baseline conversation detail**, late turn (6 or 7): the chat span
   input showing pages of stale product records, token count visible.
3. **Fixed conversation detail**, same turn: receipts instead of records.
4. **Trace waterfall** for one baseline turn: invoke_agent → chat →
   execute_tool → chat, durations visible.
5. **Turn 6 error**: execute_tool get_product span in error state with
   `error.type = product_not_found`, plus the agent's recovery answer.
6. **LLM Calls tab** filtered to the agent/model, showing per-call input
   tokens climbing across baseline turns (or the Agents dashboard
   rollup if it reads clearer).
7. Optional: tool-errors widget showing the P99 failures across runs.

## Demo: recommendation

**Short video (60–90s) + public repo link**, over a hosted working link.
A live demo would need a hosted model endpoint (paid or flaky free
tier) and would still not show Sentry, which is the point. Video plan:
terminal running one fixed-mode conversation at sped-up pace (label the
speedup on screen), cut to the Conversations list sorted by tokens,
open baseline vs fixed turn 7, end on the results table. Every number
on screen must match the results JSON. Repo: publish the workspace code
(without `.venv`, without DSN, results JSON included) so readers can
reproduce with Ollama; the mock backend lets them run it with no model
at all, clearly labelled.

## Post outline (draft skeleton — numbers are placeholders)

Title options (pick after real numbers exist; keep the hook honest):
- "My agent re-read the whole catalog on every turn. Sentry's
  Conversations view showed me the staircase."
- "Turn 7 cost [X]× turn 1, and the user only asked about a refund"
- "The tool results from turn 1 were still in every prompt at turn 7"

Structure (challenge template headings where required):
1. Hook: the staircase number — same conversation, input tokens per
   turn climbing [2.6k → X] while the questions stayed small.
2. What I built: store-support agent, 4 tools, 36-product demo catalog
   (say it's a demo catalog), open-weight model [name], plain Python
   loop, no framework. The 7-turn script, including the P99 trap.
3. How I traced it: manual spans (invoke_agent per turn, chat, execute_tool),
   conversation id across turns, SDK 3.1 notes (sentry.op attribute,
   flush not close). Short code block.
4. What the traces showed: Conversations screenshot, per-turn token
   table, where the tokens actually were (stale tool results, not the
   system prompt, not the answers), the P99 error span and recovery,
   latency split model vs tools.
5. The fix: receipts instead of records after each turn; why no
   summariser model call; the compact-mode ablation and what it ruled out.
6. Results: median table (latency, model/tool calls, tool errors,
   input/output/total tokens, checks), reference-cost translation with
   cited price, what did not improve (within-turn search results are
   still verbose — compact mode numbers), limits (one scripted
   conversation, one small local model, latency measured on a shared
   CPU box).
7. Demo video + repo + reproduce steps (Ollama model pull, DSN env,
   one command).
8. Closing: the general lesson in one or two sentences, in Salam's
   voice. No tidy moralising paragraph.

Writing rules: human voice, concrete specifics, no invented anecdotes
(the baseline is "the first version I wrote for this experiment", not a
production incident), at most 1–2 em-dashes in the whole post, no
mention of agent infrastructure or how the post was produced, every
number traceable to the results JSON or a cited page.

## Risks / blockers

- **No DSN yet** (parent task): nothing can be verified in the Sentry UI
  until then; span shapes follow the official conventions and SDK 3.1
  behaviour verified locally, but the first smoke run is the real test.
- **Local model availability**: no Ollama/llama.cpp model was installed
  on this VM at build time. llama-cpp-python 0.3.38 was built and installed into `.venv`
  successfully during the build session; the Qwen2.5-3B GGUF download
  (2.1 GB, slow link) was still in progress in `models/` at last check
  (resume with `curl -C -` if partial). Once the GGUF is complete:
  `MODEL_PATH=models/qwen2.5-3b-instruct-q4_k_m.gguf .venv/bin/python run_experiment.py --backend llamacpp --mode all --runs 5` If neither backend can be made to
  run here, the fallback is parent/Salam running the same commands on a
  machine with Ollama — the code needs only Python + sentry-sdk + a
  model endpoint.
- **Small-model tool calling**: 1.5–3B models sometimes skip tools or
  invent arguments. Mitigations: temperature 0, explicit system prompt,
  named product ids in user turns, checks that catch it, medians over
  5 runs, and reporting misbehaviour instead of hiding it.
- **Latency noise** on a shared 4-core VM: tokens are the headline;
  latency is supporting evidence with the caveat stated.
- **Cost in Sentry UI** will likely read $0 for a local model. Planned
  for: reference-price translation in the post, clearly labelled.
- **Deadline**: Dec 27 11:59 PM PST. Real runs + screenshots + video +
  writing need one focused session; do not leave the DSN step to the
  last day.
