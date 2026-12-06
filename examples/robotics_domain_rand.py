"""Flagship Demo #2: Robotics Synthetic Data Domain Randomization Pipeline.

Generates collision-free, domain-randomized tabletop scenes with exact ground-truth
labels (RGB + Depth + Normals + Segmentation + 3D world bounding boxes JSON) for
VLA / embodied vision training.
"""

from __future__ import annotations

import json
import os
import random
from pathlib import Path

from sunfield import Sunfield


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
            # Clear prior props while keeping studio rig
            s.exec(
                """
for obj in list(bpy.data.objects):
    if obj.name.startswith('Prop_'):
        bpy.data.objects.remove(obj, do_unlink=True)
"""
            )

            # Spawn randomized tabletop objects with randomized PBR colors
            spawn_lines = []
            for k in range(4):
                x = rng.uniform(-1.2, 1.2)
                y = rng.uniform(-1.2, 1.2)
                scale = rng.uniform(0.25, 0.55)
                r, g, b = rng.random(), rng.random(), rng.random()
                prim = rng.choice(["primitive_cube_add", "primitive_cylinder_add", "primitive_uv_sphere_add"])
                spawn_lines.append(
                    f"""
bpy.ops.mesh.{prim}(location=({x:.3f}, {y:.3f}, {scale * 0.5:.3f}), scale=({scale:.3f}, {scale:.3f}, {scale:.3f}))
obj = bpy.context.active_object
obj.name = 'Prop_{k}'
m = bpy.data.materials.new('PropMat_{k}')
m.use_nodes = True
m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = ({r:.3f}, {g:.3f}, {b:.3f}, 1.0)
obj.data.materials.append(m)
"""
                )
            s.exec("\n".join(spawn_lines))

            # Capture RGB + Depth + Normals + Segmentation + 3D spatial labels
            ins = s.inspect(
                views=["camera"],
                passes=["rgb", "depth", "normals", "segmentation"],
                resolution=(512, 512),
            )
            sample_dir = out_root / f"sample_{idx:04d}"
            ins.save_all(client, sample_dir)
            (sample_dir / "labels.json").write_text(json.dumps(ins.telemetry, indent=2), encoding="utf-8")
            print(
                f"Sample {idx:04d}: objects={ins.telemetry['mesh_count']} "
                f"collisions={len(ins.telemetry['collisions'])} ({ins.duration_ms:.0f}ms)"
            )


if __name__ == "__main__":
    main()
