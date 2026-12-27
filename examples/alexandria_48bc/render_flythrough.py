#!/usr/bin/env python3
"""Render the Great Library of Alexandria (48 BC) in Pure Blender 5.2.5 LTS Cycles OptiX on Sunfield.

Usage:
    export SUNFIELD_API_KEY="sunfield_sk_..."
    uv run --with sunfield python examples/alexandria_48bc/render_flythrough.py --mode preview5
    uv run --with sunfield python examples/alexandria_48bc/render_flythrough.py --mode full240 --res 1920 1080 --samples 48
"""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

from sunfield import Sunfield


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("preview5", "full240"), default="preview5")
    ap.add_argument("--samples", type=int, default=48)
    ap.add_argument("--res", nargs=2, type=int, default=[1280, 720])
    ap.add_argument("--max-cost", type=float, default=2.50)
    ap.add_argument("--out", default="./out_alexandria")
    args = ap.parse_args()

    api_key = os.environ.get("SUNFIELD_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("Set SUNFIELD_API_KEY first (get $1.00 free GPU credits at https://sunfield.dev/login)")

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    src = (Path(__file__).parent / "build_alexandria.py").read_text(encoding="utf-8")
    code = "ALEXANDRIA_FLYTHROUGH = True\n" + src

    sf = Sunfield(api_key=api_key)
    with sf.sessions.create(preset="empty", memory_gb=16, label=f"alexandria-{args.mode}") as s:
        print(f"Session {s.session_id} ready on Sunfield Blender 5.2.5 LTS RTX 3090")
        s.stage_assets([
            "hdri.kloofendal_48d_partly_cloudy_puresky",
            "model.boulder_01",
            "model.namaqualand_boulder_02",
        ])
        t0 = time.time()
        res_exec = s.exec(code)
        print(f"Scene built in {time.time() - t0:.2f}s | ok={res_exec.ok}")
        if not res_exec.ok:
            raise SystemExit(f"Exec failed: {res_exec.error}\n{res_exec.stderr}")

        if args.mode == "preview5":
            frames = [1, 60, 120, 180, 240]
            job = s.render(
                resolution=tuple(args.res),
                samples=args.samples,
                frames=frames,
                use_denoising=True,
                max_cost_usd=args.max_cost,
                timeout_s=600.0,
            )
            print(f"Preview5 done | job={job.job_id} | {job.gpu_seconds:.2f} GPU-s | ${job.cost_usd:.5f}")
            for fr, art in zip(frames, job.artifacts):
                dest = out_dir / f"preview_f{fr:04d}.png"
                dest.write_bytes(sf.download_artifact(art.artifact_id))
                print(f"  Saved {dest}")
        else:
            frames = list(range(1, 241))
            job = s.render_frames(
                frames=frames,
                resolution=tuple(args.res),
                samples=args.samples,
                use_denoising=True,
                compile_video=True,
                video_fps=24,
                video_crf=18,
                max_cost_usd=args.max_cost,
                timeout_s=7200.0,
                async_mode=True,
                label="alexandria-48bc-240f-1080p24",
            )
            print(f"Submitted 240f job={job.job_id} | status={job.status}", flush=True)
            last_done = -1

            def _on_progress(st) -> None:
                nonlocal last_done
                prog = st.progress or {}
                done = prog.get("frames_completed", prog.get("frames_done", st.frames_rendered))
                if done != last_done or st.status not in ("running", "queued", "pending"):
                    last_done = done
                    print(f"  [{st.status}] {done}/240 | {st.gpu_seconds:.1f} GPU-s | ${st.cost_usd:.4f}", flush=True)

            st = sf.wait_for_job(job.job_id, poll_interval_s=12.0, timeout_s=7200.0, on_progress=_on_progress)
            if st.status != "completed":
                raise SystemExit(f"Job {job.job_id} ended with status={st.status}: {st.error}")
            mp4_path = out_dir / "Alexandria_48BC_1080p24_Cycles.mp4"
            sf.download_job_video(job.job_id, mp4_path, fps=24, crf=18)
            receipt = {
                "job_id": job.job_id,
                "frames": 240,
                "resolution": args.res,
                "samples": args.samples,
                "gpu_seconds": st.gpu_seconds,
                "cost_usd": st.cost_usd,
                "mp4": str(mp4_path),
            }
            (out_dir / "flythrough_receipt.json").write_text(json.dumps(receipt, indent=2))
            print(f"Saved {mp4_path} ({mp4_path.stat().st_size / 1e6:.2f} MB) | {st.gpu_seconds:.1f} GPU-s | ${st.cost_usd:.4f}")


if __name__ == "__main__":
    main()
