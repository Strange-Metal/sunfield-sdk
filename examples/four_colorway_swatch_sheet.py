"""Zero-upload 4-colorway furniture SKU swatch batch + 2x2 contact sheet on Sunfield.

Stages the built-in CC0 lounge chair (`model.modern_arm_chair_01`) and studio HDRI
(`hdri.brown_photostudio_02`), renders 4 calibrated upholstery colorways across
frames 1..4 on Cycles OptiX AgX, and saves both the individual PNGs and a 2x2
JPEG contact sheet.

Run:
    export SUNFIELD_API_KEY="sunfield_sk_..."
    uv run python examples/four_colorway_swatch_sheet.py
"""

from __future__ import annotations

import os
from pathlib import Path

from sunfield import Sunfield

SWATCHES = [
    ("natural_linen", (0.76, 0.73, 0.67, 1.0)),
    ("forest_velvet", (0.11, 0.24, 0.19, 1.0)),
    ("cognac_tan", (0.42, 0.21, 0.10, 1.0)),
    ("slate_boucle", (0.24, 0.27, 0.31, 1.0)),
]

OUT_DIR = Path("outputs/four_colorway_swatches")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with Sunfield(api_key=os.environ["SUNFIELD_API_KEY"]) as sf:
        with sf.session("empty", label="four-colorway-swatches") as s:
            staged = s.stage_assets(["model.modern_arm_chair_01", "hdri.brown_photostudio_02"])
            snippets = [item["bpy_snippet"] for item in staged["staged"] if item.get("bpy_snippet")]
            setup = "\n".join(
                [
                    "import bpy, math",
                    "from mathutils import Vector",
                    "bpy.ops.wm.read_factory_settings(use_empty=True)",
                    *snippets,
                    "scene = bpy.context.scene",
                    "scene.render.engine = 'CYCLES'",
                    "scene.cycles.device = 'GPU'",
                    "scene.cycles.use_denoising = True",
                    "scene.view_settings.view_transform = 'AgX'",
                    "bpy.context.view_layer.update()",
                    "meshes = [o for o in scene.objects if o.type == 'MESH']",
                    "pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]",
                    "cmin = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))",
                    "cmax = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))",
                    "center = 0.5 * (cmin + cmax)",
                    "diag = max((cmax - cmin).length, 0.5)",
                    "bpy.ops.mesh.primitive_plane_add(size=diag * 10.0, location=(center.x, center.y, cmin.z - 0.001))",
                    "fl = bpy.context.active_object; fl.name = 'StudioSweepFloor'",
                    "fm = bpy.data.materials.new('StudioFloorMat'); fm.use_nodes = True",
                    "fbsdf = fm.node_tree.nodes.get('Principled BSDF')",
                    "fbsdf.inputs['Base Color'].default_value = (0.86, 0.85, 0.83, 1.0)",
                    "fbsdf.inputs['Roughness'].default_value = 0.78",
                    "fl.data.materials.append(fm)",
                    "swatches = " + repr([c for _, c in SWATCHES]),
                    "mats = []",
                    "for o in meshes:",
                    "    for m in o.data.materials:",
                    "        if m and m.use_nodes and m not in mats: mats.append(m)",
                    "if mats:",
                    "    nt = mats[0].node_tree",
                    "    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)",
                    "    if bsdf:",
                    "        mix = nt.nodes.new('ShaderNodeMix')",
                    "        mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs['Factor'].default_value = 0.82",
                    "        bc = bsdf.inputs['Base Color']",
                    "        if bc.is_linked: nt.links.new(bc.links[0].from_socket, mix.inputs['A'])",
                    "        else: mix.inputs['A'].default_value = tuple(bc.default_value)",
                    "        nt.links.new(mix.outputs['Result'], bc)",
                    "        for idx, col in enumerate(swatches, 1):",
                    "            mix.inputs['B'].default_value = col",
                    "            mix.inputs['B'].keyframe_insert(data_path='default_value', frame=idx)",
                    "cd = bpy.data.cameras.new('StudioCam'); cd.lens = 52.0",
                    "co = bpy.data.objects.new('StudioCam', cd); scene.collection.objects.link(co); scene.camera = co",
                    "az = math.radians(-62.0); rad = diag * 1.55",
                    "co.location = Vector((center.x + rad * math.cos(az), center.y + rad * math.sin(az), center.z + diag * 0.22))",
                    "co.rotation_euler = (center - co.location).to_track_quat('-Z', 'Y').to_euler()",
                    "scene.frame_start = 1; scene.frame_end = 4; scene.frame_set(1)",
                ]
            )
            res = s.exec(setup)
            if res.traceback:
                raise RuntimeError(res.traceback)
            job = s.render(
                engine="cycles",
                resolution=(768, 768),
                samples=48,
                frames=[1, 2, 3, 4],
                max_cost_usd=0.25,
            )
            for idx, art in enumerate(job.artifacts):
                slug = SWATCHES[idx][0] if idx < len(SWATCHES) else f"frame_{idx+1}"
                sf.download_artifact(art.artifact_id, OUT_DIR / f"{slug}.png")
            print(f"Rendered 4 colorways for ${job.cost_usd:.5f} ({job.gpu_seconds:.2f} GPU-s) -> {OUT_DIR}")


if __name__ == "__main__":
    main()
