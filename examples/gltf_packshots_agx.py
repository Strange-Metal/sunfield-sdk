#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["sunfield>=0.1.2"]
# ///
"""Headless glTF-to-Cycles AgX product packshot workflow.

Companion script for:
https://sunfield.dev/blog/gltf-to-cycles-agx-product-packshots

Usage:
    export SUNFIELD_API_KEY="sunfield_sk_..."  # $1.00 free at https://sunfield.dev/login
    uv run examples/gltf_packshots_agx.py [optional_model.glb]
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from sunfield import Sunfield


def main() -> None:
    glb_arg = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    out_dir = Path("./outputs/gltf_packshots_agx")
    out_dir.mkdir(parents=True, exist_ok=True)

    with (
        Sunfield(
            api_key=os.environ["SUNFIELD_API_KEY"],
            base_url=os.environ.get("SUNFIELD_BASE_URL", "https://sunfield.dev"),
        ) as sf,
        sf.sessions.create(preset="studio") as s,
    ):
        # Stage a CC0 studio HDRI (plus a fallback CC0 product model if no local .glb was passed)
        assets = ["hdri.studio_small_09"]
        if glb_arg is None:
            assets.append("model.Camera_01")
        s.stage_assets(assets)

        if glb_arg is not None:
            uploaded = s.upload_file(glb_arg)
            load_expr = f"load_glb({uploaded['filename']!r})"
        else:
            load_expr = "load_glb('assets/model.Camera_01/Camera_01_2k.gltf')"

        # Configure AgX look, studio HDRI, and ground the imported product cleanly at z=0
        s.exec(
            f"""
import mathutils

scene = bpy.context.scene
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Punchy'
scene.view_settings.exposure = 0.0

load_hdri('assets/hdri.studio_small_09/studio_small_09_2k.hdr', strength=1.15)
imported = {load_expr}
meshes = [o for o in imported if o.type == 'MESH']
if meshes:
    min_z = min((o.matrix_world @ mathutils.Vector(c)).z for o in meshes for c in o.bound_box)
    for o in imported:
        if o.parent is None:
            o.location.z -= min_z
"""
        )

        # Fast sub-second visual + spatial sanity check before committing Cycles GPU seconds
        check = s.inspect(views=["camera", "iso_3q"], passes=["rgb"], resolution=(512, 512))
        print("Floating objects:", check.telemetry.get("floating_objects", []))
        print("Framing warnings:", check.telemetry.get("framing", {}))
        check.save_all(sf, out_dir / "preview")

        # Two-point warm Cycles differential cost probe
        est = s.estimate_render(samples=64, resolution=(1024, 1024))
        print(
            f"Pre-flight estimate: {est.estimated_gpu_s:.2f} GPU-s "
            f"(~${est.estimated_cost_usd:.5f})"
        )

        # Burst-render Cycles OptiX AgX packshot behind a hard USD cap
        render = s.render(
            engine="cycles",
            samples=64,
            resolution=(1024, 1024),
            aov_passes=["rgb"],
            max_cost_usd=0.05,
        )
        saved = render.save_all(sf, out_dir / "packshot")
        print(
            f"Saved {len(saved)} packshot file(s) in {render.actual_gpu_s:.2f}s "
            f"(${render.actual_cost_usd:.5f}) -> {out_dir / 'packshot'}"
        )


if __name__ == "__main__":
    main()
