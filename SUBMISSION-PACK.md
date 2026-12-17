# Sentry Agent Tracing submission pack — status 2026-12-17

Deadline: **27 Dec 2026, 11:59 PM PST** (= 28 Dec 1:59 PM Dhaka).
Entry: published DEV post @aheadkit, tag `#sentrychallenge`
(template also pre-fills `devchallenge`). One entry. $1,000 × 3.

## Account state (verified in browser 2026-12-17)
- Org **AheadKit**, slug `aheadkit`, https://aheadkit.sentry.io/
- Developer plan $0/month + Business Plan Trial until 31 Dec 2026,
  no payment method on file.
- **No project yet** — that is the next browser step.

## Verified locally 2026-12-17 (no DSN)
- Tests: 4/4 pass (`.venv/bin/python tests/test_agent.py`).
- sentry-sdk 3.1.0 installed; instrumentation in
  `store_agent/tracing.py` reads `SENTRY_DSN` from env only,
  no-op without it. Spans: `gen_ai.invoke_agent` per turn,
  `gen_ai.chat` (model, input/output messages, usage tokens),
  `gen_ai.execute_tool` (arguments, result, error status +
  `error.type`); conversation id across all 7 turns.
- Mock smoke (all modes ×1) runs clean, checks 14/14 each,
  1 tool error/run. **Mock token counts are estimates — never
  publish.** Same for the 2026-12-14 llama.cpp 1-run trial:
  prompt/script were fixed after it, so those numbers are
  pre-fix and must not publish. Headline numbers come only
  from the fresh DSN runs below.
- Model file present: `models/qwen2.5-3b-instruct-q4_k_m.gguf`
  (2.0 GB, gitignored).

## Remaining, in order
1. **Browser:** in aheadkit.sentry.io create a **Python**
   project (suggested name `storefront-scout`), copy its DSN.
   DSN goes only into the shell env / a local `.env` that is
   gitignored — never chat, repo, or post.
2. **Smoke run (1 conversation, debug on):**
   `SENTRY_DEBUG=1 SENTRY_DSN=... MODEL_PATH=models/qwen2.5-3b-instruct-q4_k_m.gguf .venv/bin/python run_experiment.py --backend llamacpp --mode baseline --runs 1`
   Wait ~1 min, then Sentry → Explore → Agents →
   Conversations. Confirm: 1 conversation, 7 turns,
   chat+tool spans under invoke_agent, token counts on chat
   spans, turn-6 tool span in error. Do not burn real runs
   until the smoke conversation is visible.
3. **Real runs:** 3 runs/mode recommended on this VM
   (~9 min/conversation → ~80 min for 9; 5/mode ≈ 2.2 h):
   `SENTRY_ENVIRONMENT=challenge SENTRY_DSN=... MODEL_PATH=... .venv/bin/python run_experiment.py --backend llamacpp --mode all --runs 3`
   Report medians as-is; never cherry-pick. If prompt needs
   fixing, re-run ALL modes.
4. **Tables:** `.venv/bin/python report.py results/<file>.json`.
   Reference-cost translation only with a price verified that
   day from the provider's pricing page, cited in the post.
5. **Screenshots** (list in PLAN.md): Conversations sorted by
   tokens (money shot), baseline vs fixed late-turn detail,
   trace waterfall, turn-6 error span, LLM Calls rollup.
   Crop browser chrome, keep conversation ids visible.
6. **Demo:** 60–90 s video per PLAN.md (terminal sped up,
   labelled; Conversations list; baseline vs fixed turn 7;
   results table). Upload unlisted, link in post.
7. **Repo:** publish this directory (no `.venv`, no `models/`,
   no DSN; results JSON included) under marketersalam-ux,
   fresh-clone mock run test.
8. **Publish:** fill `devto-post-draft.md` placeholders from
   the real results JSON + screenshots + demo/repo links,
   tells-scan, publish with `#sentrychallenge`, verify on
   the tag page. Owner approves before publishing.

## Honesty rules
- Demo catalog and fixed demo currency rate are labelled as such.
- Local model cost is $0; money only at a cited reference price.
- Baseline is "the first version I wrote for this experiment",
  not a production incident. No invented anecdotes.
- Latency caveat: shared CPU VM; tokens are the headline.

## Update 2026-12-17 night — steps 2–4 DONE
- Project `storefront-scout` created; DSN in local `.env` only.
- Smoke (env=smoke, baseline ×1, conv_2c610f5873d34eeb): 673.50s,
  in=45,607 out=1,301, checks 12/14, 13 span envelopes sent, flush OK,
  no send errors. It exposed two prompt bugs (turn 6 searched instead
  of fetching P99, so no error span; turn 7 hallucinated a 14-day
  refund). System prompt fixed (fetch exact IDs; totals fetch each
  product; refunds always check policy tool) and `max_tokens=512`
  added after an uncapped run stalled >25 min. Smoke numbers are
  pre-fix — do not publish.
- Real runs (env=challenge, 3/mode, all traces sent, flush OK):
  results/llamacpp-challenge-20261217.json + report-20261217.md.
  Medians: baseline total 58,664 tok, checks 39/42; fixed 30,291
  (-48.4%), 40/42; compact 19,983 (-65.9%), 36/42. Baseline per-turn
  input staircase 2,795 → 13,704 (4.9×). Turn-6 error span present in
  baseline runs 2–3 and all compact runs; fixed searched instead
  (0 tool errors). Turn-7 refund check mostly fails — stated in draft.
- Reference cost: gpt-6-luna $0.10/$0.50 per 1M, OpenAI pricing page
  verified 2026-12-17 (developers.openai.com/api/docs/pricing):
  $6.41 / $3.58 / $2.28 per 1,000 conversations.
- devto-post-draft.md numbers/tables/cost/limits filled. Remaining
  placeholders: DEMO_URL, REPO_URL, screenshots, CLOSING.
- Conversation ids for screenshots: baseline conv_6e73f2cde80d4607
  (has error span), fixed conv_760b366b09824829 (14/14),
  compact conv_218be4ad494c480b.
