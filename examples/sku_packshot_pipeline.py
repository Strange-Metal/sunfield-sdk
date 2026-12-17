#!/usr/bin/env python3
"""Drop-in Sunfield CLI batch pipeline: 1 master Blender/glTF SKU -> 20 colorway packshots + 48-frame 360 turntable.

Usage:
    export SUNFIELD_API_KEY="sunfield_sk_..."
    uv run --with httpx python examples/sku_packshot_pipeline.py \
        --pack ./sku_benchmark_pack.tar.gz \
        --out ./sku_outputs \
        --resolution 2048 --samples 128 --turntable-frames 48

Outputs:
    <out>/packshots/<upholstery>__<frame>.png   (20 colorways on #F4F3F0 shadow-catcher cyclorama)
    <out>/turntable_48f.mp4                     (48-frame 360-degree studio spin, H.264 CRF 18)
    <out>/manifest.json                         (SHA-256 checksums, GPU-seconds, wall timings, USD cost)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import statistics
import time
from pathlib import Path

import httpx

UPHOLSTERIES = [
    {
        "id": "cognac_leather",
        "label": "Cognac Aniline Leather",
        "tex_dir": "brown_leather",
        "scale": 4.2,
        "tint": (0.24, 0.070, 0.022, 1.0),
        "tint_fac": 0.62,
        "rough_min": 0.24,
        "rough_max": 0.42,
        "sheen": 0.0,
        "sheen_rough": 0.50,
        "sheen_tint": (0.45, 0.22, 0.12, 1.0),
        "coat": 0.16,
        "coat_rough": 0.24,
        "bump_strength": 0.16,
    },
    {
        "id": "oatmeal_linen",
        "label": "Oatmeal Woven Linen",
        "tex_dir": "rough_linen",
        "scale": 12.5,
        "tint": (0.44, 0.37, 0.27, 1.0),
        "tint_fac": 0.72,
        "rough_min": 0.80,
        "rough_max": 0.96,
        "sheen": 0.22,
        "sheen_rough": 0.55,
        "sheen_tint": (0.85, 0.80, 0.72, 1.0),
        "coat": 0.0,
        "coat_rough": 0.50,
        "bump_strength": 0.46,
    },
    {
        "id": "forest_velvet",
        "label": "Heritage Forest Velvet",
        "tex_dir": "velour_velvet",
        "scale": 8.5,
        "tint": (0.007, 0.034, 0.018, 1.0),
        "tint_fac": 0.90,
        "rough_min": 0.62,
        "rough_max": 0.84,
        "sheen": 0.24,
        "sheen_rough": 0.40,
        "sheen_tint": (0.06, 0.20, 0.12, 1.0),
        "coat": 0.0,
        "coat_rough": 0.50,
        "bump_strength": 0.22,
    },
    {
        "id": "slate_wool",
        "label": "Nordic Slate Twill",
        "tex_dir": "denmin_fabric_02",
        "scale": 11.5,
        "tint": (0.038, 0.062, 0.095, 1.0),
        "tint_fac": 0.76,
        "rough_min": 0.78,
        "rough_max": 0.95,
        "sheen": 0.24,
        "sheen_rough": 0.52,
        "sheen_tint": (0.30, 0.40, 0.52, 1.0),
        "coat": 0.0,
        "coat_rough": 0.50,
        "bump_strength": 0.32,
    },
    {
        "id": "terracotta_weave",
        "label": "Terracotta Woven Canvas",
        "tex_dir": "hessian_230",
        "scale": 12.0,
        "tint": (0.26, 0.056, 0.024, 1.0),
        "tint_fac": 0.80,
        "rough_min": 0.80,
        "rough_max": 0.96,
        "sheen": 0.24,
        "sheen_rough": 0.52,
        "sheen_tint": (0.72, 0.34, 0.22, 1.0),
        "coat": 0.0,
        "coat_rough": 0.50,
        "bump_strength": 0.38,
    },
]

FRAMES = [
    {
        "id": "natural_oak",
        "label": "Natural White Oak",
        "tex_dir": "oak_veneer_01",
        "scale": 1.6,
        "tint": (0.44, 0.28, 0.14, 1.0),
        "tint_fac": 0.42,
        "metallic": 0.0,
        "rough_min": 0.34,
        "rough_max": 0.54,
        "coat": 0.08,
        "coat_rough": 0.32,
        "bump_strength": 0.12,
    },
    {
        "id": "smoked_walnut",
        "label": "Smoked Walnut",
        "tex_dir": "dark_wood",
        "scale": 1.6,
        "tint": (0.075, 0.032, 0.015, 1.0),
        "tint_fac": 0.65,
        "metallic": 0.0,
        "rough_min": 0.24,
        "rough_max": 0.40,
        "coat": 0.18,
        "coat_rough": 0.22,
        "bump_strength": 0.10,
    },
    {
        "id": "matte_black_steel",
        "label": "Powder-Coated Black Steel",
        "tex_dir": "metal_plate",
        "scale": 8.0,
        "tint": (0.022, 0.023, 0.025, 1.0),
        "tint_fac": 0.94,
        "metallic": 0.88,
        "rough_min": 0.26,
        "rough_max": 0.38,
        "coat": 0.04,
        "coat_rough": 0.28,
        "bump_strength": 0.025,
    },
    {
        "id": "brushed_brass",
        "label": "Brushed Architectural Brass",
        "tex_dir": "metal_plate",
        "scale": 10.0,
        "tint": (0.58, 0.39, 0.14, 1.0),
        "tint_fac": 0.92,
        "metallic": 0.97,
        "rough_min": 0.18,
        "rough_max": 0.28,
        "coat": 0.0,
        "coat_rough": 0.20,
        "bump_strength": 0.020,
    },
]


def _studio_setup_code(seed: int) -> str:
    return f'''
import bpy, math, os
from mathutils import Vector

ASSET_ROOT = SUNFIELD_FILES_DIR
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "GPU"
scene.cycles.use_denoising = True
try:
    scene.cycles.denoiser = "OPTIX"
except Exception:
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
scene.cycles.seed = {seed}
scene.cycles.use_animated_seed = False
scene.cycles.max_bounces = 8
scene.cycles.diffuse_bounces = 4
scene.cycles.glossy_bounces = 4
scene.cycles.transmission_bounces = 4
scene.cycles.transparent_max_bounces = 8
scene.cycles.sample_clamp_indirect = 10.0

scene.view_settings.view_transform = "AgX"
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    scene.view_settings.look = "None"
scene.view_settings.exposure = -0.75
scene.view_settings.gamma = 1.0

scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"

scene.render.use_compositing = True
tree = bpy.data.node_groups.new("StudioBackdropComp", "CompositorNodeTree")
scene.compositing_node_group = tree
tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
rl = tree.nodes.new("CompositorNodeRLayers")
ao = tree.nodes.new("CompositorNodeAlphaOver")
out = tree.nodes.new("NodeGroupOutput")
bg_in = ao.inputs.get("Background") or ao.inputs[1]
fg_in = ao.inputs.get("Foreground") or ao.inputs[2]
bg_in.default_value = (4.65, 4.55, 4.35, 1.0)
tree.links.new(rl.outputs["Image"], fg_in)
tree.links.new(ao.outputs["Image"], out.inputs["Image"])

blend_path = os.path.join(ASSET_ROOT, "modern_arm_chair_01", "modern_arm_chair_01_2k.blend")
with bpy.data.libraries.load(blend_path, link=False) as (src, dst):
    dst.objects = list(src.objects)
chair = next(obj for obj in dst.objects if obj and obj.type == "MESH")
scene.collection.objects.link(chair)

pivot = bpy.data.objects.new("SKU_Pivot", None)
scene.collection.objects.link(pivot)
bpy.context.view_layer.update()
bb = [chair.matrix_world @ Vector(c) for c in chair.bound_box]
cx = 0.5 * (min(v.x for v in bb) + max(v.x for v in bb))
cy = 0.5 * (min(v.y for v in bb) + max(v.y for v in bb))
min_z = min(v.z for v in bb)
chair.location = (chair.location.x - cx, chair.location.y - cy, chair.location.z - min_z)
chair.parent = pivot

sub = chair.modifiers.new("StudioSubsurf", "SUBSURF")
sub.levels = 2
sub.render_levels = 2

bpy.ops.mesh.primitive_plane_add(size=12.0, location=(0.0, 0.0, 0.0))
floor = bpy.context.active_object
floor.name = "StudioShadowCatcher"
floor.is_shadow_catcher = True
floor_mat = bpy.data.materials.new("ShadowCatcherMat")
floor_bsdf = floor_mat.node_tree.nodes.get("Principled BSDF")
floor_bsdf.inputs["Base Color"].default_value = (0.90, 0.89, 0.87, 1.0)
floor_bsdf.inputs["Roughness"].default_value = 0.90
floor.data.materials.append(floor_mat)

world = bpy.data.worlds.new("StudioWorld")
scene.world = world
wt = world.node_tree
wt.nodes.clear()
w_out = wt.nodes.new("ShaderNodeOutputWorld")
w_bg = wt.nodes.new("ShaderNodeBackground")
w_env = wt.nodes.new("ShaderNodeTexEnvironment")
w_map = wt.nodes.new("ShaderNodeMapping")
w_tc = wt.nodes.new("ShaderNodeTexCoord")
w_env.image = bpy.data.images.load(os.path.join(ASSET_ROOT, "hdri", "studio_small_09_2k.exr"), check_existing=True)
w_map.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(38.0))
w_bg.inputs["Strength"].default_value = 0.42
wt.links.new(w_tc.outputs["Generated"], w_map.inputs["Vector"])
wt.links.new(w_map.outputs["Vector"], w_env.inputs["Vector"])
wt.links.new(w_env.outputs["Color"], w_bg.inputs["Color"])
wt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

def add_softbox(name, loc, target, sx, sy, energy, color, spread_deg=80.0):
    ld = bpy.data.lights.new(name, type="AREA")
    ld.shape = "RECTANGLE"
    ld.size = sx
    ld.size_y = sy
    ld.energy = energy
    ld.color = color
    ld.spread = math.radians(spread_deg)
    lo = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(lo)
    lo.location = loc
    lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

add_softbox("Key_Softbox", (-2.2, -2.1, 2.4), (0.0, 0.0, 0.48), 2.0, 2.5, 165.0, (1.0, 0.985, 0.96), 76.0)
add_softbox("Fill_Softbox", (2.8, -1.5, 1.7), (0.0, 0.0, 0.48), 3.0, 2.2, 46.0, (0.95, 0.975, 1.0), 100.0)
add_softbox("Rim_Strip", (0.8, 2.6, 2.5), (0.0, 0.0, 0.56), 2.6, 0.8, 95.0, (1.0, 0.99, 0.97), 65.0)

cam_data = bpy.data.cameras.new("StudioCam")
cam_data.lens = 85.0
cam_data.sensor_width = 36.0
cam_obj = bpy.data.objects.new("StudioCam", cam_data)
scene.collection.objects.link(cam_obj)
cam_pos = Vector((2.08, -3.32, 1.24))
cam_obj.location = cam_pos
cam_obj.rotation_euler = (Vector((0.0, 0.0, 0.47)) - cam_pos).to_track_quat("-Z", "Y").to_euler()
scene.camera = cam_obj

ORIG_NORMALS = {{}}
for mat in chair.data.materials:
    if mat and mat.node_tree:
        for n in mat.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image and "nor" in n.image.name.lower():
                ORIG_NORMALS[mat.name] = n.image
'''


def _apply_colorway_code(uph: dict, frame: dict) -> str:
    return f'''
import bpy, os

def _find_tex(tex_dir, prefix):
    d = os.path.join(ASSET_ROOT, "textures", tex_dir)
    for fn in sorted(os.listdir(d)):
        if fn.lower().startswith(prefix):
            return os.path.join(d, fn)
    return None

def _rebuild_pbr_slot(mat_name, spec, is_frame=False):
    mat = bpy.data.materials[mat_name]
    nt = mat.node_tree
    orig_nor_img = ORIG_NORMALS.get(mat_name)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    s = float(spec["scale"])
    mp.inputs["Scale"].default_value = (s, s, s)
    use_box = is_frame
    nt.links.new(tc.outputs["Object" if use_box else "UV"], mp.inputs["Vector"])

    t_diff = nt.nodes.new("ShaderNodeTexImage")
    t_diff.image = bpy.data.images.load(_find_tex(spec["tex_dir"], "diffuse"), check_existing=True)
    if use_box:
        t_diff.projection = "BOX"
        t_diff.projection_blend = 0.25
    nt.links.new(mp.outputs["Vector"], t_diff.inputs["Vector"])

    bw = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(t_diff.outputs["Color"], bw.inputs["Color"])
    mr_val = nt.nodes.new("ShaderNodeMapRange")
    mr_val.inputs["From Min"].default_value = 0.08
    mr_val.inputs["From Max"].default_value = 0.92
    mr_val.inputs["To Min"].default_value = 0.72 if not is_frame else 0.78
    mr_val.inputs["To Max"].default_value = 1.22 if not is_frame else 1.15
    nt.links.new(bw.outputs["Val"], mr_val.inputs["Value"])

    if is_frame and spec["metallic"] == 0.0:
        mix_col = nt.nodes.new("ShaderNodeMix")
        mix_col.data_type = "RGBA"
        mix_col.blend_type = "MIX"
        mix_col.inputs["Factor"].default_value = float(spec["tint_fac"])
        mix_col.inputs["B"].default_value = tuple(spec["tint"])
        nt.links.new(t_diff.outputs["Color"], mix_col.inputs["A"])
        mul_grain = nt.nodes.new("ShaderNodeMix")
        mul_grain.data_type = "RGBA"
        mul_grain.blend_type = "MULTIPLY"
        mul_grain.inputs["Factor"].default_value = 0.55
        nt.links.new(mix_col.outputs["Result"], mul_grain.inputs["A"])
        nt.links.new(mr_val.outputs["Result"], mul_grain.inputs["B"])
        nt.links.new(mul_grain.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.inputs["Saturation"].default_value = 0.30
        nt.links.new(t_diff.outputs["Color"], hsv.inputs["Color"])
        mix_col = nt.nodes.new("ShaderNodeMix")
        mix_col.data_type = "RGBA"
        mix_col.blend_type = "MIX"
        mix_col.inputs["Factor"].default_value = float(spec["tint_fac"])
        mix_col.inputs["B"].default_value = tuple(spec["tint"])
        nt.links.new(hsv.outputs["Color"], mix_col.inputs["A"])
        mul_detail = nt.nodes.new("ShaderNodeMix")
        mul_detail.data_type = "RGBA"
        mul_detail.blend_type = "MULTIPLY"
        mul_detail.inputs["Factor"].default_value = 0.75 if not is_frame else 0.30
        nt.links.new(mix_col.outputs["Result"], mul_detail.inputs["A"])
        nt.links.new(mr_val.outputs["Result"], mul_detail.inputs["B"])
        nt.links.new(mul_detail.outputs["Result"], bsdf.inputs["Base Color"])

    t_rough = nt.nodes.new("ShaderNodeTexImage")
    t_rough.image = bpy.data.images.load(_find_tex(spec["tex_dir"], "rough"), check_existing=True)
    t_rough.image.colorspace_settings.name = "Non-Color"
    if use_box:
        t_rough.projection = "BOX"
        t_rough.projection_blend = 0.25
    nt.links.new(mp.outputs["Vector"], t_rough.inputs["Vector"])
    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.inputs["To Min"].default_value = float(spec["rough_min"])
    mr_r.inputs["To Max"].default_value = float(spec["rough_max"])
    nt.links.new(t_rough.outputs["Color"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])

    if is_frame:
        bsdf.inputs["Metallic"].default_value = float(spec["metallic"])
        if spec["metallic"] > 0.5 and "Anisotropic" in bsdf.inputs:
            bsdf.inputs["Anisotropic"].default_value = 0.35
    else:
        bsdf.inputs["Metallic"].default_value = 0.0
        bsdf.inputs["Sheen Weight"].default_value = float(spec["sheen"])
        bsdf.inputs["Sheen Roughness"].default_value = float(spec["sheen_rough"])
        bsdf.inputs["Sheen Tint"].default_value = tuple(spec["sheen_tint"])
    bsdf.inputs["Coat Weight"].default_value = float(spec["coat"])
    bsdf.inputs["Coat Roughness"].default_value = float(spec["coat_rough"])

    macro_nor_out = None
    if not is_frame and orig_nor_img is not None:
        t_orig = nt.nodes.new("ShaderNodeTexImage")
        t_orig.image = orig_nor_img
        t_orig.image.colorspace_settings.name = "Non-Color"
        nt.links.new(tc.outputs["UV"], t_orig.inputs["Vector"])
        nm_orig = nt.nodes.new("ShaderNodeNormalMap")
        nm_orig.inputs["Strength"].default_value = 0.90
        nt.links.new(t_orig.outputs["Color"], nm_orig.inputs["Color"])
        macro_nor_out = nm_orig.outputs["Normal"]

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = float(spec["bump_strength"])
    bump.inputs["Distance"].default_value = 0.0025
    nt.links.new(bw.outputs["Val"], bump.inputs["Height"])
    if macro_nor_out is not None:
        nt.links.new(macro_nor_out, bump.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

_rebuild_pbr_slot("modern_arm_chair_01_pillow", {uph!r}, is_frame=False)
_rebuild_pbr_slot("modern_arm_chair_01_legs", {frame!r}, is_frame=True)
'''


def main() -> None:
    parser = argparse.ArgumentParser(description="Run 20-SKU commercial packshot + 360 turntable batch on Sunfield.")
    parser.add_argument("--pack", type=Path, required=True, help="Path to .tar.gz containing master .blend and PBR textures.")
    parser.add_argument("--out", type=Path, default=Path("./sku_outputs"), help="Output directory.")
    parser.add_argument("--api-base", default=os.environ.get("SUNFIELD_API_URL", "https://sunfield.dev"))
    parser.add_argument("--resolution", type=int, default=2048)
    parser.add_argument("--samples", type=int, default=128)
    parser.add_argument("--turntable-frames", type=int, default=48)
    parser.add_argument("--turntable-resolution", type=int, default=1024)
    parser.add_argument("--turntable-samples", type=int, default=64)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    api_key = os.environ.get("SUNFIELD_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("SUNFIELD_API_KEY is required")

    pack_dir = args.out / "packshots"
    pack_dir.mkdir(parents=True, exist_ok=True)
    archive_sha256 = hashlib.sha256(args.pack.read_bytes()).hexdigest()
    hdrs = {"Authorization": f"Bearer {api_key}"}

    t0 = time.perf_counter()
    results = []
    with httpx.Client(base_url=args.api_base.rstrip("/"), headers=hdrs, timeout=600.0) as client:
        sess = client.post("/v1/sessions", json={"preset": "empty", "memory_gb": 8, "label": "sku-packshot-batch"}).json()
        sid = sess.get("session_id") or sess["id"]
        try:
            with args.pack.open("rb") as fh:
                up = client.post(f"/v1/sessions/{sid}/files?extract=true", files={"file": (args.pack.name, fh, "application/gzip")})
            up.raise_for_status()
            ex = client.post(f"/v1/sessions/{sid}/exec", json={"code": _studio_setup_code(args.seed), "timeout_s": 60}).json()
            if not ex.get("ok", True):
                raise RuntimeError(ex.get("traceback") or ex)

            for uph in UPHOLSTERIES:
                for frm in FRAMES:
                    sku = f"{uph['id']}__{frm['id']}"
                    st = time.perf_counter()
                    client.post(f"/v1/sessions/{sid}/exec", json={"code": _apply_colorway_code(uph, frm), "timeout_s": 30}).raise_for_status()
                    ren = client.post(
                        f"/v1/sessions/{sid}/render",
                        json={
                            "engine": "cycles",
                            "resolution": [args.resolution, args.resolution],
                            "samples": args.samples,
                            "max_cost_usd": 0.50,
                            "async_mode": False,
                        },
                    )
                    ren.raise_for_status()
                    rj = ren.json()
                    img_bytes = client.get(rj["artifacts"][0]["url"]).content
                    (pack_dir / f"{sku}.png").write_bytes(img_bytes)
                    results.append({
                        "sku": sku,
                        "gpu_seconds": rj.get("gpu_seconds", 0.0),
                        "cost_usd": rj.get("cost_usd", 0.0),
                        "wall_s": round(time.perf_counter() - st, 3),
                        "sha256": hashlib.sha256(img_bytes).hexdigest(),
                    })

            # Hero 360-degree studio turntable
            client.post(f"/v1/sessions/{sid}/exec", json={"code": _apply_colorway_code(UPHOLSTERIES[0], FRAMES[1]), "timeout_s": 30}).raise_for_status()
            step_deg = 360.0 / args.turntable_frames
            tt_code = f"""
import bpy, math
scene = bpy.context.scene
pivot = bpy.data.objects["SKU_Pivot"]
scene.frame_start = 1
scene.frame_end = {args.turntable_frames}
scene.render.fps = 24
pivot.animation_data_clear()
for f in range(1, {args.turntable_frames + 1}):
    scene.frame_set(f)
    pivot.rotation_euler = (0.0, 0.0, math.radians((f - 1) * {step_deg}))
    pivot.keyframe_insert(data_path="rotation_euler", frame=f)
"""
            client.post(f"/v1/sessions/{sid}/exec", json={"code": tt_code, "timeout_s": 30}).raise_for_status()
            job = client.post(
                f"/v1/sessions/{sid}/render",
                json={
                    "engine": "cycles",
                    "resolution": [args.turntable_resolution, args.turntable_resolution],
                    "samples": args.turntable_samples,
                    "frames": list(range(1, args.turntable_frames + 1)),
                    "max_cost_usd": 1.50,
                    "async_mode": True,
                    "compile_video": True,
                    "video_fps": 24,
                    "video_crf": 18,
                },
            ).json()
            jid = job["job_id"]
            while True:
                time.sleep(3.0)
                st = client.get(f"/v1/jobs/{jid}?compact=true").json()
                if st.get("status") in ("completed", "failed", "cancelled", "interrupted"):
                    break
            if st.get("status") != "completed":
                raise RuntimeError(f"Turntable failed: {st}")
            mp4 = client.get(f"/v1/renders/{jid}/video.mp4").content
            (args.out / "turntable_48f.mp4").write_bytes(mp4)
        finally:
            client.delete(f"/v1/sessions/{sid}")

    manifest = {
        "asset_archive_sha256": archive_sha256,
        "packshots": results,
        "turntable": {"job_id": jid, "frames": args.turntable_frames, "gpu_seconds": st.get("gpu_seconds"), "cost_usd": st.get("cost_usd")},
        "total_wall_s": round(time.perf_counter() - t0, 3),
        "packshot_median_gpu_s": round(statistics.median(r["gpu_seconds"] for r in results), 3),
    }
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
