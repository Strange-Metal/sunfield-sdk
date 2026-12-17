#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["sunfield>=0.1.2"]
# ///
"""Sutro Baths 1896: Blender 5.2 Cycles Beauty + Depth + Normals AOV pipeline.

Companion script for:
https://sunfield.dev/blog/sutro-baths

Demonstrates the exact production lessons from rebuilding the 1896 Sutro Baths
pool lane on Blender 5.2.5 LTS:
  1. Stripping untextured 42-vertex GLTF bone-shape Icosphere widgets on import.
  2. Building a Blender 5.2-safe compositor graph (`scene.compositing_node_group`
     with Title Case `Fog Glow` / `High` inputs and no legacy `use_fit` attr).
  3. Rendering aligned Cycles OptiX RGB + linear depth + world normals in one
     API call for downstream VFX compositing or 3D-conditioned neural finishing.

Usage:
    export SUNFIELD_API_KEY="sunfield_sk_..."  # $1.00 free at https://sunfield.dev/login
    uv run examples/sutro_swimmer_aovs.py
"""

from __future__ import annotations

import os
import time
from pathlib import Path

from sunfield import Sunfield

SUTRO_AOV_SCENE_BPY = r'''
import math
import bpy
import bmesh
from mathutils import Vector

# Always clear the session before rebuilding a large world to avoid memory buildup.
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "GPU"
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.015
scene.cycles.max_bounces = 8
scene.cycles.diffuse_bounces = 4
scene.cycles.glossy_bounces = 4
scene.cycles.transmission_bounces = 8
scene.cycles.transparent_max_bounces = 8
scene.cycles.sample_clamp_direct = 12.0
scene.cycles.sample_clamp_indirect = 4.0
scene.cycles.seed = 42

scene.view_settings.view_transform = "AgX"
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    pass
scene.view_settings.exposure = -3.4
scene.view_settings.gamma = 1.0


def strip_gltf_bone_widgets(imported_objects):
    """Remove untextured custom rig-bone icospheres exported by MPFB2/Rigify GLBs."""
    removed = 0
    for obj in list(imported_objects):
        if obj.type != "MESH" or obj.data is None:
            continue
        is_bone_widget = (
            obj.name.startswith("Icosphere")
            or (len(obj.data.vertices) == 42 and len(obj.data.materials) == 0)
        )
        if is_bone_widget:
            mesh = obj.data
            bpy.data.objects.remove(obj, do_unlink=True)
            if mesh.users == 0:
                bpy.data.meshes.remove(mesh)
            removed += 1
    return removed


def make_principled(name, base_color, roughness=0.5, metallic=0.0, ior=1.45, transmission=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = ior
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    return mat


def add_box(name, center, size, mat):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(size) * 0.04, segments=2, affect="EDGES")
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = center
    obj.data.materials.append(mat)
    scene.collection.objects.link(obj)
    return obj


# Golden-hour Pacific physical sky looking west through the glass curtain wall
world = bpy.data.worlds.new("SutroGoldenHour")
scene.world = world
if not world.use_nodes:
    world.use_nodes = True
wnt = world.node_tree
wnt.nodes.clear()
sky = wnt.nodes.new("ShaderNodeTexSky")
for candidate in ("MULTIPLE_SCATTERING", "SINGLE_SCATTERING", "NISHITA"):
    try:
        sky.sky_type = candidate
        break
    except TypeError:
        continue
sky.sun_disc = True
sky.sun_elevation = math.radians(8.5)
sky.sun_rotation = math.radians(172.0)
for attr, val in (("air_density", 1.6), ("dust_density", 2.4), ("ozone_density", 1.2)):
    if hasattr(sky, attr):
        setattr(sky, attr, val)
bg = wnt.nodes.new("ShaderNodeBackground")
bg.inputs["Strength"].default_value = 0.65
wout = wnt.nodes.new("ShaderNodeOutputWorld")
wnt.links.new(sky.outputs["Color"], bg.inputs["Color"])
wnt.links.new(bg.outputs["Background"], wout.inputs["Surface"])

mat_timber = make_principled("WeatheredTimber", (0.11, 0.085, 0.062), roughness=0.72)
mat_iron = make_principled("RivetedIron", (0.04, 0.042, 0.045), roughness=0.42, metallic=0.85)
mat_concrete = make_principled("WetPoolWall", (0.21, 0.20, 0.175), roughness=0.68)
mat_glass = make_principled("CoastalGlass", (0.94, 0.92, 0.87), roughness=0.14, ior=1.52, transmission=0.92)
mat_sign_bg = make_principled("DepthSignBoard", (0.09, 0.075, 0.06), roughness=0.65)
mat_sign_txt = make_principled("DepthSignPaint", (0.76, 0.72, 0.64), roughness=0.55)

# Displaced saltwater surface with layered coastal swells + swimming wake
bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=260, y_segments=180, size=12.0)
for v in bm.verts:
    x, y = v.co.x, v.co.y
    swell = (
        0.032 * math.sin(1.4 * x + 0.6 * y)
        + 0.018 * math.cos(2.7 * x - 1.9 * y)
        + 0.009 * math.sin(6.3 * x + 5.1 * y)
    )
    # V-shaped Kelvin wake trailing behind the center lane at (0, 0)
    dist = math.hypot(x, y * 1.6)
    wake = 0.045 * math.exp(-dist * 0.65) * math.cos(8.5 * dist)
    v.co.z = swell + wake
water_mesh = bpy.data.meshes.new("Saltwater_Mesh")
bm.to_mesh(water_mesh)
bm.free()
for p in water_mesh.polygons:
    p.use_smooth = True
water_obj = bpy.data.objects.new("SaltwaterSurface", water_mesh)
mat_water = make_principled("SutroSaltwater", (0.025, 0.085, 0.075), roughness=0.045, ior=1.333, transmission=0.82)
water_obj.data.materials.append(mat_water)
scene.collection.objects.link(water_obj)

# Dark submerged basin floor below the emerald water
add_box("PoolBasinFloor", (0.0, 0.0, -1.65), (24.0, 24.0, 0.2), mat_concrete)

# Rear pool bulkhead + elevated timber balcony deck + iron balustrade
add_box("PoolBulkhead", (0.0, 6.2, 0.75), (22.0, 0.8, 2.2), mat_concrete)
add_box("BalconyDeck", (-2.2, 5.5, 2.35), (12.0, 2.2, 0.22), mat_timber)
add_box("BalconyTopRail", (-2.2, 4.45, 3.35), (12.0, 0.10, 0.09), mat_timber)
add_box("BalconyMidRail", (-2.2, 4.45, 2.60), (12.0, 0.08, 0.07), mat_timber)
for idx in range(-28, 12):
    x = idx * 0.28
    add_box(f"Baluster_{idx}", (x, 4.45, 2.95), (0.045, 0.045, 0.90), mat_timber)
for x in (-6.8, -3.6, -0.4, 2.8):
    add_box(f"BalconyPost_{x:.1f}", (x, 4.45, 1.85), (0.18, 0.18, 3.6), mat_timber)

# Backlit west glass mullion curtain wall behind the pool
add_box("WestCurtainGlass", (0.0, 9.2, 4.2), (24.0, 0.04, 8.5), mat_glass)
for i in range(-12, 13):
    add_box(f"MullionV_{i}", (i * 0.95, 9.12, 4.2), (0.08, 0.14, 8.5), mat_iron)
for j in range(1, 9):
    add_box(f"MullionH_{j}", (0.0, 9.12, j * 0.95), (24.0, 0.14, 0.07), mat_iron)

# Readable 1896 depth plaques anchored directly onto the bulkhead geometry
for label, x_pos in (("6 FEET", -2.4), ("4 FEET", 1.8)):
    add_box(f"SignBoard_{label}", (x_pos, 5.76, 1.38), (0.95, 0.05, 0.28), mat_sign_bg)
    curve = bpy.data.curves.new(name=f"SignText_{label}", type="FONT")
    curve.body = label
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.size = 0.16
    curve.extrude = 0.008
    txt_obj = bpy.data.objects.new(f"SignObj_{label}", curve)
    txt_obj.location = (x_pos, 5.72, 1.38)
    txt_obj.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    txt_obj.data.materials.append(mat_sign_txt)
    scene.collection.objects.link(txt_obj)

# Water-level 42 mm cinema camera framing the saltwater wake, depth signs, balcony, and sunlit glass wall
cam_data = bpy.data.cameras.new("SutroCam")
cam_data.lens = 42.0
cam_data.sensor_width = 36.0
cam_data.dof.use_dof = True
cam_data.dof.focus_distance = 6.2
cam_data.dof.aperture_fstop = 4.0
cam = bpy.data.objects.new("SutroCam", cam_data)
cam.location = (0.0, -5.8, 0.85)
target = Vector((0.0, 4.0, 0.78))
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
scene.collection.objects.link(cam)
scene.camera = cam

# Blender 5.2 LTS compositor: build and link the node group BEFORE assigning to scene
scene.render.use_compositing = True
comp_tree = bpy.data.node_groups.new("SutroComp", "CompositorNodeTree")
comp_tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
rl = comp_tree.nodes.new("CompositorNodeRLayers")
glare = comp_tree.nodes.new("CompositorNodeGlare")
if "Type" in glare.inputs:
    glare.inputs["Type"].default_value = "Fog Glow"
if "Quality" in glare.inputs:
    glare.inputs["Quality"].default_value = "High"
if "Threshold" in glare.inputs:
    glare.inputs["Threshold"].default_value = 1.6
if "Mix" in glare.inputs:
    glare.inputs["Mix"].default_value = -0.82
out_node = comp_tree.nodes.new("NodeGroupOutput")
comp_tree.links.new(rl.outputs["Image"], glare.inputs["Image"])
comp_tree.links.new(glare.outputs["Image"], out_node.inputs["Image"])
scene.compositing_node_group = comp_tree

print(f"Scene ready: {len(scene.objects)} objects, camera={scene.camera.name}")
'''


def main() -> None:
    out_dir = Path("./outputs/sutro_swimmer_aovs")
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()

    with (
        Sunfield(
            api_key=os.environ["SUNFIELD_API_KEY"],
            base_url=os.environ.get("SUNFIELD_BASE_URL", "https://sunfield.dev"),
        ) as sf,
        sf.sessions.create(preset="empty", label="sutro_swimmer_aovs") as s,
    ):
        res = s.exec(SUTRO_AOV_SCENE_BPY, timeout_s=90.0)
        if res.stdout:
            print(res.stdout.strip())
        if not res.ok:
            raise RuntimeError(f"Scene build failed:\n{res.traceback or res.stderr}")

        # Render aligned Cycles OptiX Beauty + linear depth + world normals in one job
        job = s.render(
            engine="cycles",
            samples=128,
            resolution=(1920, 1080),
            aov_passes=["rgb", "depth", "normals"],
            use_denoising=True,
            max_cost_usd=0.20,
        )
        if not job.ok:
            raise RuntimeError(f"Render failed ({job.status}): {job.error}")
        saved = job.save_all(sf, out_dir / "sutro_lane")
        print(
            f"Saved {len(saved)} file(s) to {out_dir} in {time.perf_counter() - t0:.1f}s "
            f"({job.actual_gpu_s:.2f} GPU-s, ${job.actual_cost_usd:.5f} billed)"
        )


if __name__ == "__main__":
    main()
