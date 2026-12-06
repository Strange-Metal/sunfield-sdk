#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["sunfield>=0.1.2"]
# ///
"""Specular-metal robotics synthetic data + exact OpenCV camera intrinsics (K, R|t).

Companion script for:
https://sunfield.dev/blog/specular-metal-robotics-synthetic-data

Usage:
    export SUNFIELD_API_KEY="sunfield_sk_..."  # $1.00 free at https://sunfield.dev/login
    uv run examples/blender_45_intrinsics_aov.py
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from sunfield import Sunfield


def main() -> None:
    out_dir = Path("./outputs/robotics_intrinsics_aov")
    out_dir.mkdir(parents=True, exist_ok=True)

    with (
        Sunfield(
            api_key=os.environ["SUNFIELD_API_KEY"],
            base_url=os.environ.get("SUNFIELD_BASE_URL", "https://sunfield.dev"),
        ) as sf,
        sf.sessions.create(preset="studio") as s,
    ):
        s.stage_assets(["hdri.machine_shop_02"])

        # Build a brushed-steel fixture + fastener cluster and export OpenCV K & R|t matrices
        res = s.exec(
            """
import json, mathutils

load_hdri('assets/hdri.machine_shop_02/machine_shop_02_2k.hdr', strength=1.0)

def make_steel(name, roughness):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (0.76, 0.78, 0.80, 1.0)
    bsdf.inputs['Metallic'].default_value = 1.0
    bsdf.inputs['Roughness'].default_value = roughness
    return mat

steel_matte = make_steel('MachinedSteel', 0.24)
steel_polish = make_steel('PolishedPin', 0.08)

bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.12), scale=(0.55, 0.35, 0.12))
base = bpy.context.active_object
base.name = 'FixtureBlock'
base.data.materials.append(steel_matte)

for idx, (x, y) in enumerate([(-0.18, -0.09), (0.18, -0.09), (-0.18, 0.09), (0.18, 0.09)]):
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.04, depth=0.14, location=(x, y, 0.312))
    pin = bpy.context.active_object
    pin.name = f'DowelPin_{idx}'
    pin.data.materials.append(steel_polish)

# Compute exact OpenCV pinhole intrinsics (K) and world-to-camera (R|t)
scene = bpy.context.scene
cam = scene.camera
res_x, res_y = 1024, 1024
sensor_w = cam.data.sensor_width
fx = (cam.data.lens / sensor_w) * res_x
fy = fx
cx, cy = res_x / 2.0, res_y / 2.0

# Flip Blender camera (-Z forward, +Y up) into OpenCV camera (+Z forward, -Y up)
R_bcam2cv = mathutils.Matrix(((1, 0, 0), (0, -1, 0), (0, 0, -1)))
loc, rot = cam.matrix_world.decompose()[:2]
R_world2bcam = rot.to_matrix().transposed()
T_world2bcam = -(R_world2bcam @ loc)
R_world2cv = R_bcam2cv @ R_world2bcam
T_world2cv = R_bcam2cv @ T_world2bcam

calibration = {
    'resolution': [res_x, res_y],
    'K': [[fx, 0.0, cx], [0.0, fy, cy], [0.0, 0.0, 1.0]],
    'R_world2cv': [list(row) for row in R_world2cv],
    't_world2cv': list(T_world2cv),
}
print('CALIBRATION_JSON=' + json.dumps(calibration))
"""
        )

        cal_line = next(
            (line for line in res.stdout.splitlines() if line.startswith("CALIBRATION_JSON=")),
            "",
        )
        if cal_line:
            cal = json.loads(cal_line.removeprefix("CALIBRATION_JSON="))
            (out_dir / "camera_intrinsics.json").write_text(
                json.dumps(cal, indent=2), encoding="utf-8"
            )

        # Verify zero BVHTree collisions before spending Cycles GPU time
        check = s.inspect(
            views=["camera"],
            passes=["rgb", "depth", "normals", "segmentation"],
            resolution=(512, 512),
        )
        assert not check.telemetry.get("collisions"), f"Collisions detected: {check.telemetry['collisions']}"
        (out_dir / "spatial_telemetry.json").write_text(
            json.dumps(check.telemetry, indent=2), encoding="utf-8"
        )

        # Burst-render 1024x1024 Cycles OptiX RGB + linear Z-depth + world normals
        render = s.render(
            engine="cycles",
            samples=64,
            resolution=(1024, 1024),
            aov_passes=["rgb", "depth", "normals"],
            max_cost_usd=0.05,
        )
        saved = render.save_all(sf, out_dir / "cycles_aov")
        print(
            f"Saved {len(saved)} AOV pass(es) + camera_intrinsics.json in "
            f"{render.actual_gpu_s:.2f}s (${render.actual_cost_usd:.5f})"
        )


if __name__ == "__main__":
    main()
