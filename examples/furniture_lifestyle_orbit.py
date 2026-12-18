#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["sunfield>=0.1.3"]
# ///
"""3D-to-Real Commercial Furniture Lifestyle Orbit on Sunfield (Blender 5.2.5 LTS).

Companion script for:
https://sunfield.dev/solutions/3d-to-real-video

Stages a hero furniture SKU (default: CC0 `model.modern_arm_chair_01` from the
built-in Sunfield catalog, or your own `.glb`/`.blend` via `--model`) inside a
sunlit Scandinavian apartment with pre-mounted Poly Haven botanical & ceramic
props, then renders:
  1. An N-frame 50-degree architectural camera orbit (`orbit_cycles.mp4`)
     ready for Depth-Anything-V2 extraction + open-weights Wan 2.1 VACE 14B.
  2. High-sample first & last endpoint stills (`anchor_first.png`,
     `anchor_last.png`) for Two-Anchor (FLF2V + Depth) video conditioning so
     newly revealed walls and product colorways never drift across the turn.

Usage:
    export SUNFIELD_API_KEY="sunfield_sk_..."  # $1.00 free at https://sunfield.dev/login
    uv run examples/furniture_lifestyle_orbit.py                  # 81 frames (~$0.10)
    uv run examples/furniture_lifestyle_orbit.py --frames 9       # fast smoke test (~$0.02)
    uv run examples/furniture_lifestyle_orbit.py --model chair.glb
"""

from __future__ import annotations

import argparse
import os
import time
from pathlib import Path

from sunfield import Sunfield


def build_scene_bpy(num_frames: int, custom_model_expr: str | None) -> str:
    chair_loader = (
        f"""
before = set(bpy.data.objects)
p = {custom_model_expr}
if p.lower().endswith(".blend"):
    with bpy.data.libraries.load(p, link=False) as (src, dst):
        dst.objects = list(src.objects)
    for o in dst.objects:
        if o is not None:
            scene.collection.objects.link(o)
else:
    bpy.ops.import_scene.gltf(filepath=p)
chair_objs = [o for o in set(bpy.data.objects) - before if o.type == "MESH"]
"""
        if custom_model_expr
        else """
before = set(bpy.data.objects)
load_glb("assets/model.modern_arm_chair_01/modern_arm_chair_01.gltf", location=(0, 0, 0), scale=1.0)
chair_objs = [o for o in set(bpy.data.objects) - before if o.type == "MESH"]
"""
    )

    return f'''
import math
import os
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
scene.cycles.seed = 42
scene.cycles.use_animated_seed = False
scene.cycles.max_bounces = 8
scene.cycles.diffuse_bounces = 4
scene.cycles.glossy_bounces = 4
scene.cycles.transmission_bounces = 4
scene.cycles.sample_clamp_indirect = 10.0

scene.render.fps = 16
scene.frame_start = 1
scene.frame_end = {num_frames}
scene.frame_set(1)

scene.view_settings.view_transform = "AgX"
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    scene.view_settings.look = "None"
scene.view_settings.exposure = -1.25
scene.view_settings.gamma = 1.0


def make_mat(name, base_col, rough=0.75, metallic=0.0, bump=0.04, scale=3.2):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = base_col
    mix.inputs["B"].default_value = (base_col[0] * 0.88, base_col[1] * 0.87, base_col[2] * 0.85, 1.0)
    nt.links.new(noise.outputs["Fac"], mix.inputs["Factor"])
    nt.links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])

    if bump > 0:
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.inputs["Distance"].default_value = 0.015
        nt.links.new(noise.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def normalize_group(objs, name, target_height, target_xy, ground_z=0.0, rot_z_deg=0.0):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    min_x, max_x = min(p.x for p in pts), max(p.x for p in pts)
    min_y, max_y = min(p.y for p in pts), max(p.y for p in pts)
    min_z, max_z = min(p.z for p in pts), max(p.z for p in pts)
    sc = target_height / max(max_z - min_z, 1e-4)
    cx, cy = 0.5 * (min_x + max_x), 0.5 * (min_y + max_y)
    root = bpy.data.objects.new(name, None)
    scene.collection.objects.link(root)
    for o in objs:
        o.location = (o.location.x - cx, o.location.y - cy, o.location.z - min_z)
        o.parent = root
    root.scale = (sc, sc, sc)
    root.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    root.location = (target_xy[0], target_xy[1], ground_z)
    bpy.context.view_layer.update()
    return root


def load_optional_blend_prop(blend_path, name, target_height, target_xy, ground_z=0.0, rot_z_deg=0.0):
    if not os.path.exists(blend_path):
        return None
    with bpy.data.libraries.load(blend_path, link=False) as (src, dst):
        dst.objects = list(src.objects)
    objs = [o for o in dst.objects if o is not None and o.type == "MESH"]
    for o in objs:
        scene.collection.objects.link(o)
    if not objs:
        return None
    return normalize_group(objs, name, target_height, target_xy, ground_z=ground_z, rot_z_deg=rot_z_deg)


# 1. Stage hero furniture SKU centered at origin
{chair_loader}
assert chair_objs, "No mesh objects imported for hero furniture SKU"
normalize_group(chair_objs, "HeroSKU", target_height=0.86, target_xy=(0.0, 0.0), ground_z=0.014, rot_z_deg=-22.0)

# 2. Sunlit Scandinavian apartment shell
mat_floor = make_mat("OakFloor", (0.48, 0.34, 0.20, 1.0), rough=0.38, bump=0.08, scale=1.4)
mat_rug = make_mat("WovenRug", (0.80, 0.75, 0.66, 1.0), rough=0.94, bump=0.14, scale=28.0)
mat_wall = make_mat("LimewashWall", (0.80, 0.76, 0.69, 1.0), rough=0.86, bump=0.05)
mat_trim = make_mat("WarmTrim", (0.84, 0.81, 0.75, 1.0), rough=0.52, bump=0.01)
mat_steel = make_mat("BlackSteel", (0.025, 0.026, 0.028, 1.0), rough=0.28, metallic=0.88, bump=0.01)
mat_walnut = make_mat("Walnut", (0.14, 0.07, 0.03, 1.0), rough=0.32, bump=0.05)
mat_canvas = make_mat("ArtCanvas", (0.82, 0.78, 0.71, 1.0), rough=0.92, bump=0.06)
mat_terra = make_mat("ArtTerra", (0.48, 0.21, 0.11, 1.0), rough=0.90, bump=0.06)
mat_charcoal = make_mat("ArtCharcoal", (0.09, 0.09, 0.09, 1.0), rough=0.88, bump=0.04)


def add_box(name, loc, scale, mat, bevel=0.008):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    if bevel > 0:
        b = o.modifiers.new("Bevel", "BEVEL")
        b.width = bevel
        b.segments = 2
    o.data.materials.append(mat)
    return o


add_box("Floor", (0.0, 0.4, -0.05), (7.6, 7.6, 0.10), mat_floor, bevel=0.0)
add_box("Ceiling", (0.0, 0.4, 3.15), (7.6, 7.6, 0.12), mat_trim, bevel=0.0)
add_box("BackWall", (0.0, 2.15, 1.55), (7.6, 0.18, 3.2), mat_wall, bevel=0.0)
add_box("RightWall", (3.25, 0.4, 1.55), (0.18, 7.6, 3.2), mat_wall, bevel=0.0)
add_box("BaseboardBack", (0.0, 2.05, 0.06), (7.4, 0.025, 0.12), mat_trim, bevel=0.004)
add_box("BaseboardRight", (3.15, 0.4, 0.06), (0.025, 7.4, 0.12), mat_trim, bevel=0.004)

# Tall left architectural window with black-steel mullions
add_box("LeftWallFront", (-2.35, -2.55, 1.55), (0.22, 2.7, 3.2), mat_wall, bevel=0.0)
add_box("LeftWallRear", (-2.35, 2.75, 1.55), (0.22, 2.3, 3.2), mat_wall, bevel=0.0)
add_box("LeftWallSill", (-2.35, 0.20, 0.12), (0.28, 2.9, 0.24), mat_trim, bevel=0.006)
add_box("LeftWallHeader", (-2.35, 0.20, 2.95), (0.22, 2.9, 0.40), mat_wall, bevel=0.0)
for y_m in (-1.20, -0.25, 0.68, 1.60):
    add_box(f"MullionV_{{y_m:.2f}}", (-2.34, y_m, 1.50), (0.05, 0.038, 2.55), mat_steel, bevel=0.003)
for z_m in (0.26, 1.15, 2.02, 2.74):
    add_box(f"MullionH_{{z_m:.2f}}", (-2.34, 0.20, z_m), (0.05, 2.84, 0.038), mat_steel, bevel=0.003)

add_box("WovenRug", (0.15, 0.10, 0.007), (2.35, 1.85, 0.014), mat_rug, bevel=0.005)

# Walnut side table + art book + pre-mounted Poly Haven ceramic vase & botanical plant
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.25, depth=0.032, location=(0.82, 0.22, 0.48))
ttop = bpy.context.active_object
ttop.modifiers.new("Bevel", "BEVEL").width = 0.006
ttop.data.materials.append(mat_walnut)

bpy.ops.mesh.primitive_cylinder_add(vertices=36, radius=0.065, depth=0.46, location=(0.82, 0.22, 0.24))
bpy.context.active_object.data.materials.append(mat_walnut)

add_box("CoffeeBook", (0.76, 0.16, 0.510), (0.23, 0.17, 0.026), mat_trim, bevel=0.003)
load_optional_blend_prop(
    "/opt/sunfield_assets/polyhaven/ceramic_vase_01/2k/blend/ceramic_vase_01_2k.blend",
    "HeroCeramicVase", 0.24, (0.88, 0.27), ground_z=0.496, rot_z_deg=25.0,
)
load_optional_blend_prop(
    "/opt/sunfield_assets/polyhaven/potted_plant_02/4k/blend/potted_plant_02_4k.blend",
    "HeroBotanicalPlant", 1.35, (-1.28, 1.25), ground_z=0.0, rot_z_deg=35.0,
)

add_box("WallArtFrame", (0.20, 2.02, 1.54), (1.36, 0.04, 1.02), mat_walnut, bevel=0.004)
add_box("WallArtCanvas", (0.20, 2.01, 1.54), (1.28, 0.02, 0.94), mat_canvas, bevel=0.0)
add_box("WallArtAccent1", (-0.06, 1.996, 1.48), (0.54, 0.006, 0.58), mat_terra, bevel=0.0)
add_box("WallArtAccent2", (0.44, 1.996, 1.62), (0.42, 0.006, 0.42), mat_charcoal, bevel=0.0)

# 3. Physical sky + golden afternoon sunbeam through window mullions
world = bpy.data.worlds.new("ApartmentSky")
scene.world = world
wt = world.node_tree
wt.nodes.clear()
w_out = wt.nodes.new("ShaderNodeOutputWorld")
w_bg = wt.nodes.new("ShaderNodeBackground")
sky = wt.nodes.new("ShaderNodeTexSky")
try:
    sky.sky_type = "MULTIPLE_SCATTERING"
except Exception:
    sky.sky_type = "PREETHAM"
sky.sun_disc = False
sky.sun_elevation = math.radians(24.0)
w_bg.inputs["Strength"].default_value = 0.45
wt.links.new(sky.outputs["Color"], w_bg.inputs["Color"])
wt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

sun_d = bpy.data.lights.new("GoldenSun", type="SUN")
sun_d.energy = 8.5
sun_d.color = (1.0, 0.88, 0.72)
sun_d.angle = math.radians(1.4)
sun_o = bpy.data.objects.new("GoldenSun", sun_d)
scene.collection.objects.link(sun_o)
sun_o.location = (-4.0, -0.5, 2.3)
sun_o.rotation_euler = (Vector((0.6, 0.45, 0.25)) - sun_o.location).to_track_quat("-Z", "Y").to_euler()

ld = bpy.data.lights.new("WindowFill", type="AREA")
ld.shape = "RECTANGLE"
ld.size, ld.size_y, ld.energy, ld.color = 2.4, 2.2, 125.0, (1.0, 0.96, 0.90)
lo = bpy.data.objects.new("WindowFill", ld)
scene.collection.objects.link(lo)
lo.location = (-2.05, 0.15, 1.45)
lo.rotation_euler = (Vector((0.2, 0.1, 0.6)) - lo.location).to_track_quat("-Z", "Y").to_euler()

# 4. Smooth 50-degree architectural camera orbit
cam_data = bpy.data.cameras.new("LifestyleCam")
cam_data.lens = 35.0
cam_data.sensor_width = 36.0
cam_data.dof.use_dof = True
cam_data.dof.focus_distance = 3.25
cam_data.dof.aperture_fstop = 5.0
cam_obj = bpy.data.objects.new("LifestyleCam", cam_data)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj

target = Vector((0.02, 0.16, 0.54))
n_frames = {num_frames}
denom = max(n_frames - 1, 1)
for f in range(1, n_frames + 1):
    t = (f - 1) / denom
    u = 0.78 * t + 0.22 * (3 * t * t - 2 * t * t * t)
    az = math.radians(-74.0 - 50.0 * u)
    rad = 3.28 - 0.10 * math.sin(math.pi * u)
    cz = 1.10 + 0.06 * math.sin(math.pi * u)
    pos = Vector((target.x + rad * math.cos(az), target.y + rad * math.sin(az), cz))
    cam_obj.location = pos
    cam_obj.rotation_euler = (target - pos).to_track_quat("-Z", "Y").to_euler()
    cam_obj.keyframe_insert(data_path="location", frame=f)
    cam_obj.keyframe_insert(data_path="rotation_euler", frame=f)

scene.frame_set(1)
print(f"Apartment orbit ready: {{n_frames}} frames, {{len(scene.objects)}} objects")
'''


def main() -> None:
    parser = argparse.ArgumentParser(description="Render a 50-deg furniture lifestyle orbit on Sunfield.")
    parser.add_argument("--frames", type=int, default=81, help="Number of orbit frames (default: 81 for Wan VACE)")
    parser.add_argument("--samples", type=int, default=32, help="Cycles samples per orbit frame (default: 32)")
    parser.add_argument("--model", type=Path, default=None, help="Optional local .glb or .blend hero SKU")
    parser.add_argument("--out", type=Path, default=Path("./outputs/furniture_lifestyle_orbit"))
    args = parser.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()

    with (
        Sunfield(
            api_key=os.environ["SUNFIELD_API_KEY"],
            base_url=os.environ.get("SUNFIELD_BASE_URL", "https://sunfield.dev"),
        ) as sf,
        sf.sessions.create(preset="empty", memory_gb=8, label="furniture-lifestyle-orbit") as s,
    ):
        custom_expr = None
        if args.model is not None:
            up = s.upload_file(args.model)
            custom_expr = repr(up.worker_path)
            print(f"Uploaded custom SKU {args.model.name} -> {up.worker_path}")
        else:
            s.stage_assets(["model.modern_arm_chair_01"])
            print("Staged CC0 catalog SKU model.modern_arm_chair_01")

        res = s.exec(build_scene_bpy(args.frames, custom_expr), timeout_s=90.0)
        if res.stdout:
            print(res.stdout.strip())
        if not res.ok:
            raise RuntimeError(f"Scene build failed:\n{res.traceback or res.stderr}")

        # 1. Render N-frame orbit MP4 for depth extraction + Wan 2.1 VACE 14B
        orbit = s.render_frames(
            frames=list(range(1, args.frames + 1)),
            engine="cycles",
            samples=args.samples,
            resolution=(1280, 720),
            compile_video=True,
            video_fps=16,
            video_crf=18,
            max_cost_usd=1.50,
        )
        orbit = sf.wait_for_job(orbit.job_id)
        if not orbit.ok:
            raise RuntimeError(f"Orbit render failed ({orbit.status}): {orbit.error}")
        mp4_path = args.out / "orbit_cycles.mp4"
        sf.download_job_video(orbit.job_id, mp4_path, fps=16, crf=18)
        print(f"Saved {mp4_path} ({orbit.actual_gpu_s:.2f} GPU-s, ${orbit.actual_cost_usd:.5f})")

        # 2. Render crisp 128-spp start/mid/end anchors for Three-Anchor (F0 + F40 + F80 + Depth) video
        mid_frame = 1 + (args.frames - 1) // 2
        anchor_frames = sorted({1, mid_frame, args.frames})
        anchors = s.render_frames(
            frames=anchor_frames,
            engine="cycles",
            samples=128,
            resolution=(1280, 720),
            compile_video=False,
            max_cost_usd=0.35,
        )
        anchors = sf.wait_for_job(anchors.job_id)
        if not anchors.ok:
            raise RuntimeError(f"Anchor render failed ({anchors.status}): {anchors.error}")
        saved = anchors.save_all(sf, args.out / "anchor")
        print(
            f"Saved {len(saved)} endpoint anchor(s) in {time.perf_counter() - t0:.1f}s total "
            f"(anchors: {anchors.actual_gpu_s:.2f} GPU-s, ${anchors.actual_cost_usd:.5f})"
        )


if __name__ == "__main__":
    main()
