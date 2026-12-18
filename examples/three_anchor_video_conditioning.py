#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["sunfield>=0.1.3"]
# ///
"""Three-Anchor (F0 + F40 + F80) 3D-to-Real Video Conditioning on Sunfield.

Companion script for:
https://sunfield.dev/solutions/3d-to-real-video
https://sunfield.dev/blog/blender-depth-pass-to-wan-vace-workflow-guide

Demonstrates the exact Sunfield side of the 60-second Sutro Baths 1896 cinema
pipeline:
  1. Stages any local `.blend` / `.glb` (or builds a zero-upload vaulted
     architectural colonnade demo if `--scene` is omitted) inside one warm
     headless Blender 5.2.5 LTS GPU session on Sunfield.
  2. Renders an 81-frame (`5.06s @ 16 fps`) Cycles OptiX camera track at
     `832x480` (`cycles_81f.mp4`) for global clip-wide (`p1..p99`)
     Depth-Anything-V2-Large extraction.
  3. Renders three high-sample keyframes (`f01`, `f41`, `f81` at `1280x720`)
     for Three-Anchor Wan 2.1 VACE 14B (`mask[0]=mask[40]=mask[80]=0`,
     `reference_images=[f01, f41, f81]`), locking both perspective and color
     grade across the full 5-second shot.
  4. Writes a `vace_manifest.json` ready for any Apache-2.0 Wan 2.1 VACE 14B
     worker.

Usage:
    export SUNFIELD_API_KEY="sunfield_sk_..."  # $1.00 free at https://sunfield.dev/login
    uv run examples/three_anchor_video_conditioning.py --frames 9   # fast smoke test (~$0.02)
    uv run examples/three_anchor_video_conditioning.py --frames 81  # full 5s VACE shot (~$0.14)
    uv run examples/three_anchor_video_conditioning.py --scene my_hall.blend --frames 81
"""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

from sunfield import Sunfield


def build_demo_colonnade_bpy(num_frames: int) -> str:
    """Build a zero-upload vaulted iron-and-glass poolside colonnade with a smooth dolly."""
    return f'''
import math
import bpy
from mathutils import Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "GPU"
scene.cycles.use_denoising = True
try:
    scene.cycles.denoiser = "OPTIX"
except Exception:
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
scene.cycles.seed = 1896
scene.cycles.use_animated_seed = False
scene.cycles.max_bounces = 8
scene.cycles.diffuse_bounces = 4
scene.cycles.glossy_bounces = 4
scene.cycles.sample_clamp_indirect = 10.0

scene.render.fps = 16
scene.frame_start = 1
scene.frame_end = {num_frames}
scene.view_settings.view_transform = "AgX"
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    scene.view_settings.look = "None"
scene.view_settings.exposure = -0.35


def make_pbr(name, color, rough=0.45, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    return mat


mat_iron = make_pbr("RivetedIron", (0.08, 0.13, 0.10), rough=0.42, metallic=0.82)
mat_wood = make_pbr("WetRedwood", (0.24, 0.13, 0.08), rough=0.22, metallic=0.0)
mat_plaster = make_pbr("WarmCream", (0.78, 0.74, 0.65), rough=0.68, metallic=0.0)
mat_water = make_pbr("EmeraldPool", (0.02, 0.15, 0.14), rough=0.06, metallic=0.0)

# Pool basin + wet timber pier
bpy.ops.mesh.primitive_plane_add(size=1, location=(0.0, 14.0, 0.0))
pool = bpy.context.active_object
pool.name = "SaltwaterPool"
pool.scale = (14.0, 32.0, 1.0)
pool.data.materials.append(mat_water)

bpy.ops.mesh.primitive_cube_add(size=1, location=(-3.6, 14.0, 0.28))
pier = bpy.context.active_object
pier.name = "RedwoodPier"
pier.scale = (3.4, 32.0, 0.56)
pier.data.materials.append(mat_wood)

# Arched iron colonnade ribs + cream side gallery
for i in range(9):
    y = i * 3.6
    for x in (-5.0, 5.0):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, 4.2))
        col = bpy.context.active_object
        col.scale = (0.36, 0.36, 8.4)
        col.data.materials.append(mat_iron)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.0, y, 8.3))
    beam = bpy.context.active_object
    beam.scale = (10.4, 0.28, 0.34)
    beam.data.materials.append(mat_iron)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-5.8, y + 1.8, 2.6))
    wall = bpy.context.active_object
    wall.scale = (0.4, 3.6, 5.2)
    wall.data.materials.append(mat_plaster)

# Physical sky + warm golden coastal sun
world = bpy.data.worlds.new("CoastalSun")
scene.world = world
world.use_nodes = True
wt = world.node_tree
wt.nodes.clear()
w_out = wt.nodes.new("ShaderNodeOutputWorld")
w_bg = wt.nodes.new("ShaderNodeBackground")
sky = wt.nodes.new("ShaderNodeTexSky")
try:
    sky.sky_type = "MULTIPLE_SCATTERING"
except Exception:
    sky.sky_type = "NISHITA"
sky.sun_disc = True
sky.sun_elevation = math.radians(14.0)
sky.sun_rotation = math.radians(215.0)
w_bg.inputs["Strength"].default_value = 0.75
wt.links.new(sky.outputs["Color"], w_bg.inputs["Color"])
wt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

# Smooth forward architectural dolly (strictly forward parallax)
cam_data = bpy.data.cameras.new("DollyCam")
cam_data.lens = 28.0
cam_data.sensor_width = 36.0
cam_obj = bpy.data.objects.new("DollyCam", cam_data)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj

n_frames = {num_frames}
denom = max(n_frames - 1, 1)
for f in range(1, n_frames + 1):
    t = (f - 1) / denom
    u = 0.85 * t + 0.15 * (3 * t * t - 2 * t * t * t)
    pos = Vector((-1.9 + 0.55 * u, -2.0 + 13.5 * u, 1.75 + 0.45 * u))
    target = Vector((0.4, 18.0 + 8.0 * u, 2.2))
    cam_obj.location = pos
    cam_obj.rotation_euler = (target - pos).to_track_quat("-Z", "Y").to_euler()
    cam_obj.keyframe_insert(data_path="location", frame=f)
    cam_obj.keyframe_insert(data_path="rotation_euler", frame=f)

scene.frame_set(1)
print(f"Colonnade ready: {{n_frames}} frames, {{len(scene.objects)}} objects")
'''


def load_custom_scene_bpy(worker_path: str, num_frames: int) -> str:
    """Open a user-uploaded .blend or import a .glb and set frame range."""
    return f'''
import bpy

path = {worker_path!r}
if path.lower().endswith(".blend"):
    bpy.ops.wm.open_mainfile(filepath=path)
else:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "GPU"
scene.cycles.use_denoising = True
scene.render.fps = 16
scene.frame_start = 1
scene.frame_end = {num_frames}
scene.frame_set(1)
print(f"Loaded custom scene: {{path}} ({{len(scene.objects)}} objects)")
'''


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Render a Three-Anchor (F0 + F40 + F80) Cycles pass on Sunfield for Wan 2.1 VACE 14B."
    )
    parser.add_argument("--scene", type=Path, default=None, help="Optional local .blend or .glb")
    parser.add_argument("--frames", type=int, default=81, help="Frame count (81 = 5.06s @ 16fps for Wan VACE)")
    parser.add_argument("--samples", type=int, default=24, help="Cycles samples for the 81f depth-source pass")
    parser.add_argument("--anchor-samples", type=int, default=64, help="Cycles samples for the 3 anchor stills")
    parser.add_argument("--out", type=Path, default=Path("./outputs/three_anchor_vace"))
    args = parser.parse_args()

    if args.frames < 3:
        raise SystemExit("--frames must be >= 3 to compute start/mid/end anchors")

    mid_frame = 1 + (args.frames - 1) // 2
    anchor_frames = [1, mid_frame, args.frames]
    args.out.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()

    with (
        Sunfield(
            api_key=os.environ["SUNFIELD_API_KEY"],
            base_url=os.environ.get("SUNFIELD_BASE_URL", "https://sunfield.dev"),
        ) as sf,
        sf.sessions.create(preset="empty", memory_gb=8, label="three-anchor-vace") as s,
    ):
        if args.scene is not None:
            up = s.upload_file(args.scene)
            setup_code = load_custom_scene_bpy(up.worker_path, args.frames)
        else:
            setup_code = build_demo_colonnade_bpy(args.frames)

        res = s.exec(setup_code, timeout_s=120.0)
        if res.stdout:
            print(res.stdout.strip())
        if not res.ok:
            raise RuntimeError(f"Scene setup failed:\n{res.traceback or res.stderr}")

        # 1. Three high-sample keyframes (F0, F_mid, F_end) for Three-Anchor VACE conditioning
        anchors = s.render_frames(
            frames=anchor_frames,
            engine="cycles",
            samples=args.anchor_samples,
            resolution=(1280, 720),
            compile_video=False,
            max_cost_usd=0.30,
        )
        anchors = sf.wait_for_job(anchors.job_id)
        if not anchors.ok:
            raise RuntimeError(f"Anchor render failed ({anchors.status}): {anchors.error}")
        anchor_files = anchors.save_all(sf, args.out / "anchors")
        print(f"Saved {len(anchor_files)} anchors ({anchor_frames}): {anchors.actual_gpu_s:.2f} GPU-s (${anchors.actual_cost_usd:.5f})")

        # 2. Full N-frame Cycles sequence at native VACE 832x480 for global p1..p99 depth extraction
        seq = s.render_frames(
            frames=list(range(1, args.frames + 1)),
            engine="cycles",
            samples=args.samples,
            resolution=(832, 480),
            compile_video=True,
            video_fps=16,
            video_crf=18,
            max_cost_usd=1.50,
        )
        seq = sf.wait_for_job(seq.job_id)
        if not seq.ok:
            raise RuntimeError(f"Sequence render failed ({seq.status}): {seq.error}")
        mp4_path = args.out / "cycles_sequence.mp4"
        sf.download_job_video(seq.job_id, mp4_path, fps=16, crf=18)

        total_cost = (anchors.actual_cost_usd or 0.0) + (seq.actual_cost_usd or 0.0)
        manifest = {
            "frames": args.frames,
            "fps": 16,
            "vace_resolution": [832, 480],
            "anchor_frames_1_indexed": anchor_frames,
            "anchor_indices_0_indexed": [f - 1 for f in anchor_frames],
            "cycles_mp4": str(mp4_path),
            "anchor_files": [str(p) for p in anchor_files],
            "sunfield_receipts": {
                "anchors_job_id": anchors.job_id,
                "anchors_gpu_s": anchors.actual_gpu_s,
                "anchors_cost_usd": anchors.actual_cost_usd,
                "sequence_job_id": seq.job_id,
                "sequence_gpu_s": seq.actual_gpu_s,
                "sequence_cost_usd": seq.actual_cost_usd,
                "total_cost_usd": round(total_cost, 6),
            },
        }
        manifest_path = args.out / "vace_manifest.json"
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
        print(
            f"Done in {time.perf_counter() - t0:.1f}s | {mp4_path.name} + {len(anchor_files)} anchors "
            f"| Total Sunfield cost: ${total_cost:.5f} | Manifest: {manifest_path}"
        )


if __name__ == "__main__":
    main()
