"""CLI entrypoint for SunfieldBench v0.1 (`python -m sunfieldbench`)."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .runner import run_benchmark
from .tasks import BENCHMARK_TASKS


def main() -> int:
    p = argparse.ArgumentParser(description="SunfieldBench v0.1 — Deterministic 3D agent evaluation suite")
    p.add_argument("--list", action="store_true", help="List all 8 benchmark tasks and exit")
    p.add_argument("--run", action="store_true", help="Run benchmark live against Sunfield")
    p.add_argument("--base-url", default=os.environ.get("SUNFIELD_BASE_URL", "https://sunfield.dev"))
    p.add_argument("--tasks", default="", help="Comma-separated subset of task IDs")
    p.add_argument("--out", default="", help="Optional path to write JSON report")
    args = p.parse_args()

    if args.list or not args.run:
        for i, t in enumerate(BENCHMARK_TASKS, 1):
            print(f"{i}. [{t.category}] {t.task_id} — {t.title} (passes={','.join(t.required_passes)})")
        return 0

    api_key = os.environ.get("SUNFIELD_API_KEY", "").strip()
    if not api_key:
        print("Error: set SUNFIELD_API_KEY (claim $1.00 free at https://sunfield.dev/start)", file=sys.stderr)
        return 2

    task_ids = {s.strip() for s in args.tasks.split(",") if s.strip()} or None
    report = run_benchmark(api_key, base_url=args.base_url, task_ids=task_ids)
    payload = json.dumps(report.to_dict(), indent=2)
    if args.out:
        Path(args.out).write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if report.passed == report.total else 1


if __name__ == "__main__":
    raise SystemExit(main())
