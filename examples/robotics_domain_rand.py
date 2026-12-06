"""Flagship Demo #2: Robotics Synthetic Data Domain Randomization Pipeline.

Generates collision-free, grounded tabletop scenes with exact ground-truth labels
(RGB + Depth + Normals + Segmentation + 3D world bounding boxes JSON) for VLA /
embodied vision training, verified via Sunfield's BVHTree collision & floating checks.
"""

from __future__ import annotations

import json
import math
import os
import random
from pathlib import Path

from sunfield import Sunfield


def _sample_non_overlapping_poses(
    rng: random.Random,
    count: int = 4,
) -> list[tuple[float, float, float]]:
    """Sample (x, y, radius) placements on the tabletop with guaranteed XY clearance."""
    placed: list[tuple[float, float, float]] = []
    for _ in range(count):
        scale = rng.uniform(0.18, 0.30)
        for _attempt in range(64):
            x = rng.uniform(-1.1, 1.1)
            y = rng.uniform(-1.1, 1.1)
            if all(math.hypot(x - px, y - py) > (scale + ps) * 1.45 + 0.08 for px, py, ps in placed):
                placed.append((x, y, scale))
                break
    return placed


def main(num_scenes: int = 5) -> None:
    out_root = Path("./outputs/robotics_dataset")
    out_root.mkdir(parents=True, exist_ok=True)
    rng = random.Random(42)

    with (
        Sunfield(
            api_key=os.environ["SUNFIELD_API_KEY"],
            base_url=os.environ.get("SUNFIELD_BASE_URL", "https://sunfield.dev"),
        ) as client,
        client.sessions.create(preset="studio") as s,
    ):
        for idx in range(num_scenes):
            s.exec(
                """
for obj in list(bpy.data.objects):
    if obj.name.startswith('Prop_'):
        bpy.data.objects.remove(obj, do_unlink=True)
"""
            )

            # Default Blender cube/cylinder/sphere have half-height 1.0 before scaling,
            # so z = scale + 0.002 places each mesh cleanly on StudioFloor (z=0) with zero penetration.
            spawn_lines = []
            for k, (x, y, scale) in enumerate(_sample_non_overlapping_poses(rng, count=4)):
                r, g, b = rng.random(), rng.random(), rng.random()
                prim = rng.choice(["primitive_cube_add", "primitive_cylinder_add", "primitive_uv_sphere_add"])
                spawn_lines.append(
                    f"""
bpy.ops.mesh.{prim}(location=({x:.3f}, {y:.3f}, {scale + 0.002:.4f}), scale=({scale:.3f}, {scale:.3f}, {scale:.3f}))
obj = bpy.context.active_object
obj.name = 'Prop_{k}'
m = bpy.data.materials.new('PropMat_{k}')
m.use_nodes = True
m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = ({r:.3f}, {g:.3f}, {b:.3f}, 1.0)
obj.data.materials.append(m)
"""
                )
            s.exec("\n".join(spawn_lines))

            ins = s.inspect(
                views=["camera"],
                passes=["rgb", "depth", "normals", "segmentation"],
                resolution=(512, 512),
            )
            collisions = ins.telemetry.get("collisions") or []
            floating = ins.telemetry.get("floating_objects") or []
            assert not collisions, f"Unexpected collisions in sample {idx}: {collisions}"
            assert not floating, f"Unexpected floating objects in sample {idx}: {floating}"

            sample_dir = out_root / f"sample_{idx:04d}"
            ins.save_all(client, sample_dir)
            (sample_dir / "labels.json").write_text(json.dumps(ins.telemetry, indent=2), encoding="utf-8")
            print(
                f"Sample {idx:04d}: objects={ins.telemetry['mesh_count']} "
                f"collisions={len(collisions)} floating={len(floating)} ({ins.duration_ms:.0f}ms)"
            )


if __name__ == "__main__":
    main()
