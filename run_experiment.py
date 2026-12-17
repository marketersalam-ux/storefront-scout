#!/usr/bin/env python3
"""Run the scripted conversation N times per mode and write results JSON.

Examples:
  python run_experiment.py --backend mock --mode all --runs 3
  SENTRY_DSN=... python run_experiment.py --backend ollama --mode all --runs 5

With SENTRY_DSN unset, tracing is a no-op and everything else is identical.
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from store_agent import tracing
from store_agent.agent import MODES, StoreAgent
from store_agent.model import make_model


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--backend", choices=["mock", "ollama", "llamacpp"], default="mock")
    ap.add_argument("--mode", choices=[*MODES, "all"], default="all")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--out", default=None, help="output JSON path")
    args = ap.parse_args()

    tracing_live = tracing.init_tracing()
    modes = list(MODES) if args.mode == "all" else [args.mode]
    print(f"backend={args.backend} modes={modes} runs={args.runs} "
          f"sentry={'live' if tracing_live else 'off (no SENTRY_DSN)'}")

    all_runs = []
    for mode in modes:
        # Fresh model instance per mode: llama.cpp/Ollama prefix caching
        # would otherwise make later modes look faster for free.
        model = make_model(args.backend)
        for i in range(1, args.runs + 1):
            if hasattr(model, 'reset'):
                model.reset()
            agent = StoreAgent(model, mode=mode)
            result = agent.run_conversation()
            result["run"] = i
            all_runs.append(result)
            t = result["totals"]
            print(f"  {mode:8s} run {i}: {t['latency_s']:7.2f}s  "
                  f"model_calls={t['model_calls']} tool_calls={t['tool_calls']} "
                  f"tool_errors={t['tool_errors']}  "
                  f"in={t['input_tokens']} out={t['output_tokens']}  "
                  f"checks={t['checks_passed']}/{t['checks_total']}  "
                  f"conv={result['conversation_id']}")

    tracing.flush()

    out_path = Path(args.out) if args.out else Path(__file__).parent / "results" / (
        f"{args.backend}-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "backend": args.backend,
        "sentry_tracing_live": tracing_live,
        "environment": os.environ.get("SENTRY_ENVIRONMENT", "challenge"),
        "runs": all_runs,
        "summary": summarise(all_runs),
    }
    out_path.write_text(json.dumps(payload, indent=2))
    print(f"\nwrote {out_path}")
    print_summary(payload["summary"])
    return 0


def summarise(runs: list[dict]) -> dict:
    summary = {}
    for mode in MODES:
        rs = [r for r in runs if r["mode"] == mode]
        if not rs:
            continue
        summary[mode] = {
            "runs": len(rs),
            "tokens_estimated": any(r["tokens_estimated"] for r in rs),
            "median_latency_s": round(statistics.median(
                r["totals"]["latency_s"] for r in rs), 3),
            "median_input_tokens": int(statistics.median(
                r["totals"]["input_tokens"] for r in rs)),
            "median_output_tokens": int(statistics.median(
                r["totals"]["output_tokens"] for r in rs)),
            "median_total_tokens": int(statistics.median(
                r["totals"]["total_tokens"] for r in rs)),
            "median_model_calls": statistics.median(
                r["totals"]["model_calls"] for r in rs),
            "tool_errors_per_run": [r["totals"]["tool_errors"] for r in rs],
            "checks": f"{sum(r['totals']['checks_passed'] for r in rs)}/"
                      f"{sum(r['totals']['checks_total'] for r in rs)}",
            "per_turn_median_input_tokens": [
                int(statistics.median(r["turns"][i]["input_tokens"] for r in rs))
                for i in range(len(rs[0]["turns"]))
            ],
        }
    base = summary.get("baseline", {}).get("median_total_tokens")
    if base:
        for mode, s in summary.items():
            s["total_tokens_vs_baseline_pct"] = round(
                100 * (s["median_total_tokens"] - base) / base, 1)
    return summary


def print_summary(summary: dict) -> None:
    print("\nmode      median_s  in_tokens  out_tokens  total  vs_baseline  checks")
    for mode, s in summary.items():
        print(f"{mode:9s} {s['median_latency_s']:8.2f}  {s['median_input_tokens']:9d}  "
              f"{s['median_output_tokens']:10d}  {s['median_total_tokens']:5d}  "
              f"{s.get('total_tokens_vs_baseline_pct', 0):+10.1f}%  {s['checks']}"
              + ("  (tokens estimated)" if s["tokens_estimated"] else ""))
    for mode, s in summary.items():
        print(f"{mode} per-turn input tokens: {s['per_turn_median_input_tokens']}")


if __name__ == "__main__":
    raise SystemExit(main())
