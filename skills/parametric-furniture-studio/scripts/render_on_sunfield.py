#!/usr/bin/env python3
"""Render all 4 synchronized views of a parametric desk spec on Sunfield's hosted Blender 5.2 RTX GPUs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from sunfield import Sunfield

from check_ergonomics_and_sag import evaluate_spec


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", default="examples/walnut_desk.json")
    ap.add_argument("--out", default="./renders")
    ap.add_argument("--samples", type=int, default=96)
    ap.add_argument("--max-cost", type=float, default=0.15)
    args = ap.parse_args()

    skill_root = Path(__file__).resolve().parent.parent
    spec_path = Path(args.spec)
    if not spec_path.exists():
        spec_path = skill_root / args.spec
    spec = json.loads(spec_path.read_text(encoding="utf-8"))

    fit = evaluate_spec(spec)
    if not fit["all_passed"]:
        raise SystemExit(f"Ergonomic / sag check failed: {json.dumps(fit, indent=2)}")

    builder_src = (Path(__file__).resolve().parent / "build_desk_blender.py").read_text(encoding="utf-8")
    exec_code = builder_src + f"\nbuild_scene({json.dumps(spec)})\n"

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    sf = Sunfield()
    with sf.sessions.create(preset="empty", label="parametric-desk-studio") as s:
        s.exec(exec_code)
        check = s.inspect(views=["camera", "iso_3q"])
        collisions = (check.telemetry or {}).get("collisions") or []
        print(f"Pre-flight inspect: {check.duration_ms:.0f} ms | collisions={len(collisions)}")

        job = s.render(
            resolution=(1280, 960),
            samples=args.samples,
            frames=[1, 2, 3, 4],
            use_denoising=True,
            max_cost_usd=args.max_cost,
        )
        print(f"Rendered 4 views | {job.gpu_seconds:.2f} GPU-s | ${job.cost_usd:.5f}")
        for idx, art in enumerate(job.artifacts, start=1):
            dest = out_dir / f"desk_view_{idx:02d}.png"
            dest.write_bytes(sf.download_artifact(art.artifact_id))
            print(f"  Saved {dest}")


if __name__ == "__main__":
    main()
