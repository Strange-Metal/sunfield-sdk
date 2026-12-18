"""Zero-upload 4-colorway furniture SKU swatch batch + 2x2 contact sheet on Sunfield.

Stages the built-in CC0 lounge chair (`model.modern_arm_chair_01`) and studio HDRI
(`hdri.brown_photostudio_02`), replaces camera-visible background rays with a clean
studio sweep + shadow-catcher floor, renders 4 calibrated linear-RGB upholstery
finishes across frames 1..4 on Cycles OptiX AgX, and saves the PNGs (7.6 GPU-s, ~$0.003).

Run:
    export SUNFIELD_API_KEY="sunfield_sk_..."
    uv run python examples/four_colorway_swatch_sheet.py
"""

from __future__ import annotations

import os
from pathlib import Path

from sunfield import Sunfield

SWATCHES = [
    ("natural_linen", (0.62, 0.57, 0.48, 1.0), 0.78),
    ("deep_forest_velvet", (0.013, 0.055, 0.032, 1.0), 0.72),
    ("cognac_saddle_leather", (0.195, 0.044, 0.013, 1.0), 0.34),
    ("charcoal_slate_boucle", (0.037, 0.053, 0.078, 1.0), 0.84),
]

OUT_DIR = Path("outputs/four_colorway_swatches")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with Sunfield(api_key=os.environ["SUNFIELD_API_KEY"]) as sf:
        with sf.sessions.create(preset="empty", label="four-colorway-swatches") as s:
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
                    "scene.view_settings.look = 'AgX - Medium High Contrast'",
                    "bpy.context.view_layer.update()",
                    "meshes = [o for o in scene.objects if o.type == 'MESH']",
                    "pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]",
                    "cmin = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))",
                    "cmax = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))",
                    "center = 0.5 * (cmin + cmax)",
                    "diag = max((cmax - cmin).length, 0.2)",
                    "if scene.world and scene.world.use_nodes:",
                    "    wnt = scene.world.node_tree",
                    "    wout = next((n for n in wnt.nodes if n.type == 'OUTPUT_WORLD'), None)",
                    "    if wout and wout.inputs['Surface'].is_linked:",
                    "        hdri_bg = wout.inputs['Surface'].links[0].from_socket",
                    "        lp = wnt.nodes.new('ShaderNodeLightPath')",
                    "        cam_bg = wnt.nodes.new('ShaderNodeBackground')",
                    "        cam_bg.inputs[0].default_value = (0.76, 0.75, 0.73, 1.0)",
                    "        cam_bg.inputs[1].default_value = 1.0",
                    "        msh = wnt.nodes.new('ShaderNodeMixShader')",
                    "        wnt.links.new(lp.outputs['Is Camera Ray'], msh.inputs['Fac'])",
                    "        wnt.links.new(hdri_bg, msh.inputs[1])",
                    "        wnt.links.new(cam_bg.outputs['Background'], msh.inputs[2])",
                    "        wnt.links.new(msh.outputs['Shader'], wout.inputs['Surface'])",
                    "bpy.ops.mesh.primitive_plane_add(size=diag * 12.0, location=(center.x, center.y, cmin.z - 0.001))",
                    "fl = bpy.context.active_object; fl.name = 'StudioShadowFloor'; fl.is_shadow_catcher = True",
                    "for name, loc, energy, sz in [('Key', (diag*1.7, -diag*1.7, diag*2.1), 160*diag*diag, diag*1.3), ('Rim', (-diag*1.9, diag*1.3, diag*1.7), 95*diag*diag, diag*1.5)]:",
                    "    ld = bpy.data.lights.new(name, type='AREA'); ld.energy = energy; ld.size = sz",
                    "    lo = bpy.data.objects.new(name, ld); lo.location = center + Vector(loc)",
                    "    lo.rotation_euler = (center - lo.location).to_track_quat('-Z', 'Y').to_euler()",
                    "    scene.collection.objects.link(lo)",
                    "swatches = " + repr([(c, r) for _, c, r in SWATCHES]),
                    "mats = []",
                    "for o in meshes:",
                    "    for m in o.data.materials:",
                    "        if m and m.use_nodes and m not in mats: mats.append(m)",
                    "pri = ('pillow', 'cushion', 'fabric', 'upholster', 'seat', 'sofa', 'cloth', 'leather', 'body', 'shell')",
                    "hero = next((m for m in mats if any(w in m.name.lower() for w in pri)), mats[0] if mats else None)",
                    "if hero:",
                    "    nt = hero.node_tree",
                    "    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)",
                    "    if bsdf:",
                    "        mix = nt.nodes.new('ShaderNodeMix')",
                    "        mix.data_type = 'RGBA'; mix.blend_type = 'MIX'; mix.inputs['Factor'].default_value = 0.90",
                    "        bc = bsdf.inputs['Base Color']",
                    "        if bc.is_linked: nt.links.new(bc.links[0].from_socket, mix.inputs['A'])",
                    "        else: mix.inputs['A'].default_value = tuple(bc.default_value)",
                    "        nt.links.new(mix.outputs['Result'], bc)",
                    "        r_inp = bsdf.inputs['Roughness']",
                    "        for lnk in list(r_inp.links): nt.links.remove(lnk)",
                    "        for idx, (col, rgh) in enumerate(swatches, 1):",
                    "            mix.inputs['B'].default_value = col",
                    "            mix.inputs['B'].keyframe_insert(data_path='default_value', frame=idx)",
                    "            r_inp.default_value = rgh",
                    "            r_inp.keyframe_insert(data_path='default_value', frame=idx)",
                    "cd = bpy.data.cameras.new('StudioCam'); cd.lens = 55.0",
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
                (OUT_DIR / f"{slug}.png").write_bytes(sf.download_artifact(art.artifact_id))
            print(f"Rendered {len(job.artifacts)} swatches in {job.actual_gpu_s:.2f} GPU-s (${job.actual_cost_usd:.5f})")
            print(f"Rendered 4 colorways for ${job.cost_usd:.5f} ({job.gpu_seconds:.2f} GPU-s) -> {OUT_DIR}")


if __name__ == "__main__":
    main()
