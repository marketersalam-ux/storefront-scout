#!/usr/bin/env python3
"""Turn a results JSON into the markdown tables the post needs.

Usage: python report.py results/ollama-....json [--reference-price-per-1m-input 0.15 --reference-price-per-1m-output 0.60 --reference-model "gpt-4o-mini"]

Cost translation is optional and only printed when reference prices are
passed explicitly, so a price is never silently baked into the numbers.
The model actually run is local and costs $0; the reference column answers
"what would this conversation cost on a hosted model at these rates?"
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("results")
    ap.add_argument("--reference-model", default=None)
    ap.add_argument("--reference-price-per-1m-input", type=float, default=None)
    ap.add_argument("--reference-price-per-1m-output", type=float, default=None)
    args = ap.parse_args()

    payload = json.loads(Path(args.results).read_text())
    runs, summary = payload["runs"], payload["summary"]
    model = runs[0]["model"] if runs else "?"
    print(f"Backend: {payload['backend']}  Model: {model}  "
          f"Sentry tracing live: {payload['sentry_tracing_live']}")
    if any(r["tokens_estimated"] for r in runs):
        print("WARNING: token counts in this file are ESTIMATES (mock backend). "
              "Do not publish them as measured usage.\n")

    print("| Mode | Median latency | Model calls | Tool calls | Tool errors | "
          "Input tokens | Output tokens | Total tokens | vs baseline | Checks |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for mode, s in summary.items():
        rs = [r for r in runs if r["mode"] == mode]
        print(f"| {mode} | {s['median_latency_s']:.2f}s | {s['median_model_calls']:g} | "
              f"{statistics.median(r['totals']['tool_calls'] for r in rs):g} | "
              f"{s['tool_errors_per_run']} | {s['median_input_tokens']:,} | "
              f"{s['median_output_tokens']:,} | {s['median_total_tokens']:,} | "
              f"{s.get('total_tokens_vs_baseline_pct', 0):+.1f}% | {s['checks']} |")

    print("\nMedian input tokens per turn (the staircase):\n")
    turns = len(next(iter(summary.values()))["per_turn_median_input_tokens"])
    print("| Mode | " + " | ".join(f"Turn {i+1}" for i in range(turns)) + " |")
    print("|---|" + "---|" * turns)
    for mode, s in summary.items():
        print(f"| {mode} | " + " | ".join(
            f"{v:,}" for v in s["per_turn_median_input_tokens"]) + " |")

    if args.reference_price_per_1m_input and args.reference_price_per_1m_output:
        print(f"\nReference cost at {args.reference_model or 'stated'} rates "
              f"(${args.reference_price_per_1m_input}/1M input, "
              f"${args.reference_price_per_1m_output}/1M output), per conversation:\n")
        for mode, s in summary.items():
            cost = (s["median_input_tokens"] * args.reference_price_per_1m_input
                    + s["median_output_tokens"] * args.reference_price_per_1m_output) / 1e6
            print(f"- {mode}: ${cost:.4f}  (${cost * 1000:.2f} per 1,000 conversations)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
