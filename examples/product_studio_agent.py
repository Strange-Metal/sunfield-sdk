"""Flagship Demo #1: Autonomous Product Studio Agent.

Demonstrates the complete Sunfield agent loop:
1. Compose a stylized product hero scene in a warm stateful sandbox
2. Run fast EEVEE `inspect()` to detect spatial bugs (floating product / framing)
3. Auto-correct geometry based on spatial JSON telemetry
4. `fork(3)` to explore 3 studio lighting setups in parallel
5. Burst-render final 1024x1024 Cycles OptiX hero shots with a hard `max_cost_usd` guardrail
"""

from __future__ import annotations

import os
from pathlib import Path

from sunfield import Sunfield


def main() -> None:
    out_dir = Path("./outputs/product_studio")
    out_dir.mkdir(parents=True, exist_ok=True)

    with (
        Sunfield(
            api_key=os.environ["SUNFIELD_API_KEY"],
            base_url=os.environ.get("SUNFIELD_BASE_URL", "https://sunfield.dev"),
        ) as client,
        client.sessions.create(preset="studio") as s,
    ):
        # 1. Build a minimalist luxury perfume bottle (intentionally placed floating at z=1.5!)
        s.exec(
            """
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.42, depth=1.1, location=(0, 0, 1.5))
bottle = bpy.context.active_object
bottle.name = 'HeroBottle'
bpy.ops.object.shade_smooth()

mat = bpy.data.materials.new('AmberGlass')
mat.use_nodes = True
bsdf = mat.node_tree.nodes['Principled BSDF']
bsdf.inputs['Base Color'].default_value = (0.85, 0.45, 0.12, 1.0)
bsdf.inputs['Roughness'].default_value = 0.08
bsdf.inputs['IOR'].default_value = 1.52
if 'Transmission Weight' in bsdf.inputs:
    bsdf.inputs['Transmission Weight'].default_value = 0.85
bottle.data.materials.append(mat)
"""
        )

        # 2. Fast visual + spatial feedback loop
        check = s.inspect(views=["camera", "iso_3q"], passes=["rgb", "depth"])
        print("Initial floating objects:", check.telemetry["floating_objects"])

        # 3. Self-correct: drop floating HeroBottle onto the studio floor (z=0)
        if "HeroBottle" in check.telemetry["floating_objects"]:
            bottle_info = next(o for o in check.telemetry["objects"] if o["name"] == "HeroBottle")
            drop_z = bottle_info["bbox_min"][2]
            s.exec(f"bpy.data.objects['HeroBottle'].location.z -= {drop_z:.4f}")
            check2 = s.inspect(views=["camera"], passes=["rgb"])
            print("Post-fix floating objects:", check2.telemetry["floating_objects"])

        # 4. Fork into 3 lighting moods in parallel
        moods = [
            ("warm_golden", (1.0, 0.72, 0.45), 420.0),
            ("cool_minimal", (0.75, 0.88, 1.0), 360.0),
            ("dramatic_rim", (1.0, 0.95, 0.90), 650.0),
        ]
        branches = s.fork(count=len(moods))
        try:
            for branch, (mood_name, color, energy) in zip(branches, moods):
                branch.exec(
                    f"""
light = bpy.data.objects['StudioKeyLight'].data
light.color = {color}
light.energy = {energy}
"""
                )
                preview = branch.inspect(views=["camera"], passes=["rgb"], resolution=(512, 512))
                preview.save_all(client, out_dir / f"preview_{mood_name}")

            # 5. Burst-render the winning branch on Cycles OptiX with hard spend cap
            final = branches[0].render(
                engine="cycles",
                samples=64,
                resolution=(1024, 1024),
                aov_passes=["rgb", "depth", "normals"],
                max_cost_usd=0.50,
            )
            saved = final.save_all(client, out_dir / "final_hero")
            print(f"Rendered {len(saved)} final AOVs in {final.actual_gpu_s:.2f}s (${final.actual_cost_usd:.5f})")
        finally:
            for b in branches:
                b.close()


if __name__ == "__main__":
    main()
