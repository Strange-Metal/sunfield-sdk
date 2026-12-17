"""Out-of-the-Box Flagship Demo: Midnight Rangefinder + Stateful Nordic Slate Edit.

Zero local Blender install. Zero uploaded assets. Uses only pre-mounted CC0 NVMe assets
available inside every Sunfield GPU worker.

Run:
    export SUNFIELD_API_KEY="sunfield_sk_..."
    uv run --with sunfield python examples/midnight_rangefinder.py

Measured live on https://sunfield.dev (1280x1600 Cycles OptiX @ 96 spp, AgX):
    Shot 1 (Roasted Walnut + 3100K Tungsten + Venetian Gobo): ~22s wall, ~$0.0084
    Shot 2 (Stateful edit in SAME session -> Nordic Slate Concrete): ~19s wall, ~$0.0071
    Combined 2-image stateful session: ~43s end-to-end, ~$0.0155 total billed.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

from sunfield import Sunfield

MIDNIGHT_RANGEFINDER_BPY = r'''
import math
import bpy
import bmesh
from mathutils import Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "GPU"
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.012
scene.cycles.max_bounces = 6
scene.cycles.diffuse_bounces = 3
scene.cycles.glossy_bounces = 4
scene.cycles.transmission_bounces = 6
scene.cycles.transparent_max_bounces = 6
scene.cycles.sample_clamp_direct = 10.0
scene.cycles.sample_clamp_indirect = 3.5
scene.cycles.seed = 42
scene.cycles.use_animated_seed = False

scene.view_settings.view_transform = "AgX"
try:
    scene.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    pass
scene.view_settings.exposure = -0.30
scene.view_settings.gamma = 1.0

load_hdri(
    "/opt/sunfield_assets/polyhaven/brown_photostudio_02/8k/exr/brown_photostudio_02_8k.exr",
    strength=0.07,
    rotation_z_deg=124.0,
)

# Beveled studio desk slab with top plane at z = 0.0
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
for v in bm.verts:
    v.co.x *= 1.60
    v.co.y *= 1.10
    v.co.z = (v.co.z - 0.5) * 0.04
bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.004, segments=3, affect="EDGES")
slab_mesh = bpy.data.meshes.new("DeskSlab_Mesh")
bm.to_mesh(slab_mesh)
bm.free()
slab = bpy.data.objects.new("DeskSlab", slab_mesh)
scene.collection.objects.link(slab)
for p in slab.data.polygons:
    p.use_smooth = True

def style_pbr_box(
    mat, scale, rot_deg=0.0, value=0.10, sat=1.15,
    rough_range=(0.45, 0.72), spec_ior=0.14, normal_strength=1.0, tint=None,
):
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(rot_deg))
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    for n in nt.nodes:
        if n.type == "TEX_IMAGE":
            n.projection = "BOX"
            n.projection_blend = 0.18
            nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
        if n.type == "NORMAL_MAP":
            n.inputs["Strength"].default_value = normal_strength
    if bsdf.inputs["Base Color"].is_linked:
        src = bsdf.inputs["Base Color"].links[0].from_socket
        nt.links.remove(bsdf.inputs["Base Color"].links[0])
        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.inputs["Saturation"].default_value = sat
        hsv.inputs["Value"].default_value = value
        nt.links.new(src, hsv.inputs["Color"])
        out_sock = hsv.outputs["Color"]
        if tint is not None:
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs["Factor"].default_value = 1.0
            mix.inputs[7].default_value = (*tint, 1.0)
            nt.links.new(out_sock, mix.inputs[6])
            out_sock = mix.outputs[2]
        nt.links.new(out_sock, bsdf.inputs["Base Color"])
    if bsdf.inputs["Roughness"].is_linked:
        rsrc = bsdf.inputs["Roughness"].links[0].from_socket
        nt.links.remove(bsdf.inputs["Roughness"].links[0])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["To Min"].default_value = rough_range[0]
        mr.inputs["To Max"].default_value = rough_range[1]
        nt.links.new(rsrc, mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec_ior
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.0
    return mat

walnut_mat = style_pbr_box(
    load_pbr(
        "BlackWalnutDesk",
        color="/opt/sunfield_assets/polyhaven/black_walnut_veneer_01/4k/pbr/albedo.png",
        roughness="/opt/sunfield_assets/polyhaven/black_walnut_veneer_01/4k/pbr/roughness.png",
        normal="/opt/sunfield_assets/polyhaven/black_walnut_veneer_01/4k/pbr/normal.exr",
        ao="/opt/sunfield_assets/polyhaven/black_walnut_veneer_01/4k/pbr/ao.png",
    ),
    scale=2.2, rot_deg=14.0, value=0.075, sat=1.22,
    rough_range=(0.46, 0.72), spec_ior=0.14, normal_strength=1.05, tint=(0.82, 0.62, 0.46),
)
slab.data.materials.append(walnut_mat)

# Textured architectural backdrop wall
wall_mesh = bpy.data.meshes.new("BackdropWall_Mesh")
bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1.4)
for v in bm.verts:
    x, y, _ = v.co
    v.co = Vector((x, 0.36, y + 0.55))
bm.to_mesh(wall_mesh)
bm.free()
wall = bpy.data.objects.new("BackdropWall", wall_mesh)
scene.collection.objects.link(wall)
wall.data.materials.append(
    style_pbr_box(
        load_pbr(
            "DarkPlasterBackdrop",
            color="/opt/sunfield_assets/polyhaven/brushed_concrete/4k/pbr/albedo.png",
            roughness="/opt/sunfield_assets/polyhaven/brushed_concrete/4k/pbr/roughness.png",
            normal="/opt/sunfield_assets/polyhaven/brushed_concrete/4k/pbr/normal.exr",
        ),
        scale=1.6, value=0.11, sat=0.70, rough_range=(0.82, 0.96),
        spec_ior=0.12, normal_strength=0.65, tint=(0.85, 0.76, 0.68),
    )
)

# Ground pre-mounted 4K rangefinder camera flush to z = 0.0
objs = load_blend("/opt/sunfield_assets/polyhaven/Camera_01/4k/blend/Camera_01_4k.blend", location=(0, 0, 0), scale=1.0)
meshes = [o for o in objs if o.type == "MESH" and not o.name.startswith("wdg_")]
cam_root = bpy.data.objects.new("HeroRangefinderRoot", None)
scene.collection.objects.link(cam_root)
for o in objs:
    if o.parent is None:
        o.parent = cam_root
cam_root.rotation_euler = (0.0, 0.0, math.radians(-23.0))
cam_root.location = (0.002, -0.010, 0.0)
bpy.context.view_layer.update()
pts = [o.matrix_world @ Vector(b) for o in meshes for b in o.bound_box]
cam_root.location.z -= min(p.z for p in pts)
bpy.context.view_layer.update()
pts = [o.matrix_world @ Vector(b) for o in meshes for b in o.bound_box]
cam_mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
cam_mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
hero_center = (cam_mn + cam_mx) * 0.5

for m in bpy.data.materials:
    if m.name.startswith("Camera") and m.use_nodes:
        for n in m.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED" and n.inputs["Base Color"].is_linked:
                src = n.inputs["Base Color"].links[0].from_socket
                m.node_tree.links.remove(n.inputs["Base Color"].links[0])
                hsv = m.node_tree.nodes.new("ShaderNodeHueSaturation")
                hsv.inputs["Saturation"].default_value = 0.82
                hsv.inputs["Value"].default_value = 0.78
                m.node_tree.links.new(src, hsv.inputs["Color"])
                m.node_tree.links.new(hsv.outputs["Color"], n.inputs["Base Color"])

def add_area_light(name, loc, target, energy, kelvin=None, color=None, size_x=0.3, size_y=0.2, spread_deg=55.0, visible_glossy=True):
    ldata = bpy.data.lights.new(f"{name}_Data", type="AREA")
    ldata.shape = "RECTANGLE"
    ldata.size, ldata.size_y, ldata.energy = float(size_x), float(size_y), float(energy)
    ldata.color = color if color is not None else sunfield_kit.kelvin_to_rgb(kelvin or 5500)
    if hasattr(ldata, "spread"):
        ldata.spread = math.radians(spread_deg)
    obj = bpy.data.objects.new(name, ldata)
    obj.location = loc
    obj.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    obj.visible_camera = False
    obj.visible_glossy = visible_glossy
    scene.collection.objects.link(obj)
    return obj

add_area_light("KeySoftbox", (-0.44, -0.24, 0.34), (hero_center.x - 0.005, hero_center.y, hero_center.z + 0.012), 6.2, kelvin=3100, size_x=0.32, size_y=0.22, spread_deg=44.0)
add_area_light("RimStrip", (0.30, 0.16, 0.13), (hero_center.x + 0.01, hero_center.y, hero_center.z + 0.025), 7.5, kelvin=7800, size_x=0.032, size_y=0.34, spread_deg=30.0)
add_area_light("LensCatchlight", (-0.055, -0.37, 0.24), (hero_center.x - 0.016, hero_center.y - 0.04, hero_center.z + 0.004), 1.1, color=(0.76, 0.84, 1.0), size_x=0.12, size_y=0.018, spread_deg=26.0)
add_area_light("FillBounce", (0.38, -0.34, 0.14), (hero_center.x + 0.02, hero_center.y, hero_center.z), 0.85, kelvin=3800, size_x=0.28, size_y=0.18, spread_deg=58.0, visible_glossy=False)

gobo = sunfield_kit.create_gobo_light(
    name="GoboBackdrop", location=(-0.56, -0.14, 0.38), target=(0.02, 0.36, 0.16),
    energy_watts=52.0, kelvin=2600.0, pattern="venetian_blinds",
    spot_size_deg=56.0, spot_blend=0.55, radius_m=0.006, slat_frequency=11.0, slat_duty=0.46, gobo_contrast=0.96,
)
gobo.rotation_euler.rotate_axis("Z", math.radians(-18.0))

neg_mat = bpy.data.materials.new("NegativeFillMat")
neg_bsdf = neg_mat.node_tree.nodes["Principled BSDF"]
neg_bsdf.inputs["Base Color"].default_value = (0.003, 0.003, 0.003, 1.0)
neg_bsdf.inputs["Roughness"].default_value = 1.0
for idx, (loc, rot_z) in enumerate([((0.26, -0.20, 0.15), -30.0), ((-0.34, 0.12, 0.15), 40.0)]):
    bpy.ops.mesh.primitive_plane_add(size=0.42, location=loc)
    card = bpy.context.active_object
    card.name = f"NegFillCard_{idx}"
    card.rotation_euler = (math.radians(90.0), 0.0, math.radians(rot_z))
    card.visible_camera = False
    card.data.materials.append(neg_mat)

cam_data = bpy.data.cameras.new("HeroCamera_Data")
cam_data.lens, cam_data.sensor_width = 85.0, 36.0
cam_data.dof.use_dof = True
cam_data.dof.aperture_fstop = 11.0
cam_data.dof.aperture_blades = 9
cam_obj = bpy.data.objects.new("HeroCamera", cam_data)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj
cam_pos = Vector((0.024, -0.535, 0.148))
look_target = Vector((hero_center.x + 0.002, hero_center.y + 0.005, hero_center.z + 0.010))
cam_obj.location = cam_pos
cam_obj.rotation_euler = (look_target - cam_pos).to_track_quat("-Z", "Y").to_euler()
cam_data.dof.focus_distance = (Vector((hero_center.x - 0.005, cam_mn.y + 0.042, hero_center.z + 0.006)) - cam_pos).length

sunfield_kit.create_cinema_grade_compositor(
    preset="warm_editorial", exposure=-0.30, look="AgX - Medium High Contrast",
    bloom_threshold=2.2, bloom_mix=-0.92, anamorphic_streaks=False,
    dispersion=0.0005, vignette_strength=0.14, grain=0.0025,
)
'''

NORDIC_SLATE_EDIT_BPY = r'''
# Stateful follow-up edit in the exact same live session:
# Swap roasted walnut -> deep slate concrete + cold Nordic morning daylight
bpy.data.objects["DeskSlab"].data.materials[0] = style_pbr_box(
    load_pbr(
        "BrushedConcreteDesk",
        color="/opt/sunfield_assets/polyhaven/brushed_concrete/4k/pbr/albedo.png",
        roughness="/opt/sunfield_assets/polyhaven/brushed_concrete/4k/pbr/roughness.png",
        normal="/opt/sunfield_assets/polyhaven/brushed_concrete/4k/pbr/normal.exr",
        ao="/opt/sunfield_assets/polyhaven/brushed_concrete/4k/pbr/ao.png",
    ),
    scale=2.0, rot_deg=6.0, value=0.19, sat=0.12,
    rough_range=(0.72, 0.90), spec_ior=0.14, normal_strength=1.05, tint=(0.82, 0.89, 1.0),
)
bpy.data.objects["BackdropWall"].data.materials[0] = style_pbr_box(
    load_pbr(
        "CoolSlateBackdrop",
        color="/opt/sunfield_assets/polyhaven/brushed_concrete/4k/pbr/albedo.png",
        roughness="/opt/sunfield_assets/polyhaven/brushed_concrete/4k/pbr/roughness.png",
        normal="/opt/sunfield_assets/polyhaven/brushed_concrete/4k/pbr/normal.exr",
    ),
    scale=1.5, value=0.16, sat=0.10, rough_range=(0.84, 0.96),
    spec_ior=0.10, normal_strength=0.70, tint=(0.76, 0.85, 1.0),
)
load_hdri("/opt/sunfield_assets/polyhaven/kloofendal_48d_partly_cloudy_puresky/8k/exr/kloofendal_48d_partly_cloudy_puresky_8k.exr", strength=0.11, rotation_z_deg=68.0)

key = bpy.data.objects["KeySoftbox"]
key.location = (-0.50, -0.18, 0.34)
key.rotation_euler = (Vector((hero_center.x, hero_center.y, hero_center.z + 0.01)) - key.location).to_track_quat("-Z", "Y").to_euler()
key.data.size, key.data.size_y, key.data.color, key.data.energy = 0.52, 0.36, (0.74, 0.86, 1.0), 11.5
if hasattr(key.data, "spread"):
    key.data.spread = math.radians(52.0)

bpy.data.objects["RimStrip"].data.color = (0.68, 0.82, 1.0)
bpy.data.objects["RimStrip"].data.energy = 5.5
bpy.data.objects["GoboBackdrop"].data.energy = 0.0
bpy.data.objects["FillBounce"].data.color = (0.74, 0.86, 1.0)
bpy.data.objects["FillBounce"].data.energy = 0.55

add_area_light("NorthWindowWallWash", (-0.58, 0.02, 0.34), (0.10, 0.36, 0.16), 16.0, color=(0.68, 0.82, 1.0), size_x=0.35, size_y=0.55, spread_deg=48.0, visible_glossy=False)
sunfield_kit.create_cinema_grade_compositor(
    preset="neutral_film", exposure=-0.35, look="AgX - Medium High Contrast",
    bloom_threshold=2.4, bloom_mix=-0.95, anamorphic_streaks=False,
    dispersion=0.0004, vignette_strength=0.12, grain=0.0020,
)
'''


def main() -> None:
    out_dir = Path("./outputs/midnight_rangefinder")
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()

    with (
        Sunfield(
            api_key=os.environ["SUNFIELD_API_KEY"],
            base_url=os.environ.get("SUNFIELD_BASE_URL", "https://sunfield.dev"),
        ) as sf,
        sf.sessions.create(preset="empty", label="midnight_rangefinder") as s,
    ):
        s.exec(MIDNIGHT_RANGEFINDER_BPY, timeout_s=90.0)
        walnut = s.render(
            engine="cycles",
            samples=96,
            resolution=(1280, 1600),
            use_denoising=True,
            max_cost_usd=0.25,
        )
        walnut.save_all(sf, out_dir / "walnut_tungsten")
        print(f"Shot 1 (Walnut Tungsten): {walnut.actual_gpu_s:.2f} GPU-s (${walnut.actual_cost_usd:.5f})")

        # Stateful edit in the exact same live session (~80 ms)
        s.exec(NORDIC_SLATE_EDIT_BPY, timeout_s=90.0)
        slate = s.render(
            engine="cycles",
            samples=96,
            resolution=(1280, 1600),
            use_denoising=True,
            max_cost_usd=0.25,
        )
        slate.save_all(sf, out_dir / "nordic_slate")
        print(f"Shot 2 (Nordic Slate):    {slate.actual_gpu_s:.2f} GPU-s (${slate.actual_cost_usd:.5f})")
        print(f"Done in {time.perf_counter() - t0:.1f}s -> {out_dir}")


if __name__ == "__main__":
    main()
