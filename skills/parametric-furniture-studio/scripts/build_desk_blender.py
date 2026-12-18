"""Parametric Tobacco Walnut & Aged Brass Studio Desk (Blender 5.2 Cycles OptiX).

Reads millimeter dimensions from a JSON spec and generates 4 synchronized views:
  Frame 1: Warm sunlit living-room hero view
  Frame 2: Rounded fluted walnut corner + aged brass inlay close-up
  Frame 3: Overhead 3/4 cutaway with rear cable lid & left drawer open
  Frame 4: Clean orthographic front elevation for workshop RFQ verification

Runs identically locally (`blender --background --python build_desk_blender.py -- ...`)
or remotely inside a Sunfield Blender 5.2 GPU sandbox (`render_on_sunfield.py`).
"""

from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector


DEFAULT_SPEC = {
    "name": "Tobacco Walnut & Aged Brass Studio Desk",
    "dimensions_mm": {
        "width": 1800,
        "depth": 800,
        "height": 745,
        "top_thickness": 32,
        "apron_height": 95,
        "leg_inset_x": 110,
        "leg_inset_y": 85,
        "leg_diameter": 46,
        "cable_trough_width": 1240,
        "cable_trough_depth": 145,
        "cable_trough_height": 115,
        "drawer_width": 440,
        "drawer_depth": 480,
        "drawer_height": 82,
        "drawer_slide_travel": 380,
    },
}


def make_walnut_material(
    name: str = "Tobacco Walnut",
    dark: tuple[float, float, float] = (0.048, 0.022, 0.010),
    light: tuple[float, float, float] = (0.165, 0.088, 0.038),
    rough: float = 0.34,
    scale: float = 1.6,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = rough
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.16
        bsdf.inputs["Coat Roughness"].default_value = 0.24

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale * 0.45, scale * 3.8, scale * 3.8)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    # Organic cathedral walnut grain (noise-distorted stretched wood fibers, zero striped corduroy!)
    n_grain = nt.nodes.new("ShaderNodeTexNoise")
    n_grain.inputs["Scale"].default_value = 2.4
    n_grain.inputs["Detail"].default_value = 10.0
    n_grain.inputs["Roughness"].default_value = 0.62
    n_grain.inputs["Distortion"].default_value = 1.35
    nt.links.new(mp.outputs["Vector"], n_grain.inputs["Vector"])

    n_pore = nt.nodes.new("ShaderNodeTexNoise")
    n_pore.inputs["Scale"].default_value = 22.0
    n_pore.inputs["Detail"].default_value = 6.0
    n_pore.inputs["Roughness"].default_value = 0.72
    nt.links.new(mp.outputs["Vector"], n_pore.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = (*dark, 1.0)
    ramp.color_ramp.elements[1].position = 0.76
    ramp.color_ramp.elements[1].color = (*light, 1.0)
    nt.links.new(n_grain.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    rmap = nt.nodes.new("ShaderNodeMapRange")
    rmap.inputs["From Min"].default_value = 0.2
    rmap.inputs["From Max"].default_value = 0.8
    rmap.inputs["To Min"].default_value = max(0.16, rough - 0.10)
    rmap.inputs["To Max"].default_value = min(0.75, rough + 0.14)
    nt.links.new(n_grain.outputs["Fac"], rmap.inputs["Value"])
    nt.links.new(rmap.outputs["Result"], bsdf.inputs["Roughness"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.055
    bump.inputs["Distance"].default_value = 0.0015
    nt.links.new(n_pore.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_plaster_material(name: str = "Warm Lime Plaster") -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.86
    tc = nt.nodes.new("ShaderNodeTexCoord")
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 1.8
    n1.inputs["Detail"].default_value = 8.0
    n1.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.72, 0.67, 0.60, 1.0)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (0.83, 0.79, 0.73, 1.0)
    nt.links.new(n1.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.04
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(n1.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def make_metal_material(name: str, color: tuple[float, float, float], rough: float, metal: float = 0.96) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    return mat


def make_simple_material(name: str, color: tuple[float, float, float], rough: float = 0.65) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    return mat


def add_beveled_box(name: str, loc: tuple[float, float, float], size: tuple[float, float, float], mat: bpy.types.Material, bevel: float = 0.004) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=3, affect="EDGES", clamp_overlap=True)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.data.materials.append(mat)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def add_cylinder(name: str, loc: tuple[float, float, float], radius1: float, radius2: float, depth: float, mat: bpy.types.Material, segs: int = 28) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=radius1, radius2=radius2, depth=depth)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.data.materials.append(mat)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def aim_object(obj: bpy.types.Object, target: tuple[float, float, float]) -> None:
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def build_scene(spec: dict | None = None) -> bpy.types.Scene:
    cfg = spec or DEFAULT_SPEC
    d = cfg["dimensions_mm"]
    w = d["width"] / 1000.0
    dep = d["depth"] / 1000.0
    h = d["height"] / 1000.0
    t_top = d["top_thickness"] / 1000.0
    h_apron = d["apron_height"] / 1000.0
    ix = d["leg_inset_x"] / 1000.0
    iy = d["leg_inset_y"] / 1000.0
    r_leg = (d["leg_diameter"] / 1000.0) * 0.5
    dr_w = d["drawer_width"] / 1000.0
    dr_h = d["drawer_height"] / 1000.0
    tr_w = d["cable_trough_width"] / 1000.0
    tr_d = d["cable_trough_depth"] / 1000.0

    scene = bpy.context.scene
    for obj in list(scene.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.samples = 96
    scene.cycles.use_denoising = True
    scene.cycles.sample_clamp_indirect = 5.0
    scene.view_settings.view_transform = "AgX"
    for look in ("AgX - Punchy", "AgX - Medium High Contrast"):
        try:
            scene.view_settings.look = look
            break
        except Exception:
            pass

    walnut = make_walnut_material("Tobacco Walnut", (0.042, 0.019, 0.009), (0.155, 0.082, 0.036), rough=0.33, scale=1.7)
    oak_floor = make_walnut_material("Wide-Plank White Oak", (0.28, 0.19, 0.11), (0.44, 0.33, 0.21), rough=0.44, scale=1.1)
    brass = make_metal_material("Aged Brass", (0.74, 0.54, 0.23), 0.26, 0.96)
    aluminum = make_metal_material("Bead-Blasted Aluminum", (0.72, 0.73, 0.75), 0.28, 0.92)
    obsidian = make_metal_material("Anodized Charcoal", (0.055, 0.058, 0.064), 0.32, 0.82)
    leather = make_simple_material("Cognac Saddle Leather", (0.082, 0.038, 0.020), 0.46)
    plaster = make_plaster_material("Warm Lime Plaster")
    ceramic = make_simple_material("Stoneware Ceramic", (0.76, 0.72, 0.65), 0.34)
    screen_mat = make_simple_material("Nano-Texture Studio Glass", (0.014, 0.016, 0.020), 0.24)
    s_bsdf = screen_mat.node_tree.nodes["Principled BSDF"]
    if "Coat Weight" in s_bsdf.inputs:
        s_bsdf.inputs["Coat Weight"].default_value = 0.25
        s_bsdf.inputs["Coat Roughness"].default_value = 0.18

    # Sunlit architectural room shell with real wide-plank oak floorboards & tall baseboard molding
    plank_w = 0.215
    for pi in range(-14, 15):
        add_beveled_box(f"OakPlank_{pi}", (0.0, pi * plank_w, -0.015), (10.5, plank_w - 0.003, 0.03), oak_floor, bevel=0.0015)
    add_beveled_box("Subfloor", (0, 0, -0.04), (10.8, 7.2, 0.02), obsidian, bevel=0.0)
    add_beveled_box("Back Wall", (0, 1.18, 1.65), (10.5, 0.10, 3.3), plaster, bevel=0.0)
    add_beveled_box("Back Baseboard", (0, 1.12, 0.065), (10.5, 0.024, 0.13), plaster, bevel=0.003)
    add_beveled_box("Right Wall", (2.35, 0, 1.65), (0.10, 7.0, 3.3), plaster, bevel=0.0)
    add_beveled_box("Right Baseboard", (2.29, 0, 0.065), (0.024, 7.0, 0.13), plaster, bevel=0.003)
    # Framed minimalist linen artwork on back wall (subtle architectural depth)
    add_beveled_box("Art Frame", (-0.72, 1.115, 1.54), (0.64, 0.032, 0.84), walnut, bevel=0.003)
    add_beveled_box("Art Mat", (-0.72, 1.103, 1.54), (0.58, 0.012, 0.78), ceramic, bevel=0.001)
    add_beveled_box("Art Print", (-0.72, 1.096, 1.54), (0.42, 0.005, 0.58), make_simple_material("Ochre Study", (0.54, 0.44, 0.34), 0.90), bevel=0.0)

    # Tabletop split cleanly around recessed rear cable-trough lid
    front_depth = dep - tr_d - 0.025
    add_beveled_box("Desk Top Main", (0.0, -(dep * 0.5) + front_depth * 0.5, h - t_top * 0.5), (w, front_depth, t_top), walnut, bevel=0.008)
    # Rear flanking cheeks beside cable lid
    cheek_w = (w - tr_w) * 0.5
    rear_y = dep * 0.5 - (tr_d + 0.025) * 0.5
    for s in (-1, 1):
        add_beveled_box(f"Desk Top Rear Cheek {s}", (s * (tr_w * 0.5 + cheek_w * 0.5), rear_y, h - t_top * 0.5), (cheek_w, tr_d + 0.025, t_top), walnut, bevel=0.006)
    # Concealed rear cable trough box & brass hinge trim
    add_beveled_box("Cable Trough Liner", (0.0, rear_y, h - t_top - 0.055), (tr_w, tr_d, 0.11), leather, bevel=0.002)
    lid = add_beveled_box("Cable Trough Flip Lid", (0.0, rear_y, h - t_top * 0.5), (tr_w - 0.008, tr_d - 0.008, t_top * 0.85), walnut, bevel=0.004)
    # Animate lid closed on frames 1/2/4, propped open on frame 3!
    for fr, ang, dz, dy in [(1, 0.0, 0.0, 0.0), (2, 0.0, 0.0, 0.0), (3, math.radians(-78), 0.068, 0.045), (4, 0.0, 0.0, 0.0)]:
        scene.frame_set(fr)
        lid.location = (0.0, rear_y + dy, h - t_top * 0.5 + dz)
        lid.rotation_euler = (ang, 0.0, 0.0)
        lid.keyframe_insert("location", frame=fr)
        lid.keyframe_insert("rotation_euler", frame=fr)

    # Recessed brass trim band & under-apron rails
    z_apron = h - t_top - h_apron * 0.5
    add_beveled_box("Brass Reveal Strip", (0.0, 0.0, h - t_top - 0.004), (w - 0.012, dep - 0.012, 0.007), brass, bevel=0.001)
    add_beveled_box("Rear Apron Rail", (0.0, dep * 0.5 - iy, z_apron), (w - 2 * ix, 0.028, h_apron), walnut, bevel=0.003)
    for s in (-1, 1):
        add_beveled_box(f"Side Apron {s}", (s * (w * 0.5 - ix), 0.0, z_apron), (0.028, dep - 2 * iy, h_apron), walnut, bevel=0.003)
        # Dual side drawers with aged brass finger pulls (left drawer slides open on frame 3!)
        dx = s * (w * 0.5 - ix - dr_w * 0.5 - 0.018)
        dy_closed = -(dep * 0.5) + iy + 0.014
        dr = add_beveled_box(f"Drawer Front {s}", (dx, dy_closed, z_apron), (dr_w, 0.024, dr_h), walnut, bevel=0.003)
        pull = add_beveled_box(f"Drawer Brass Pull {s}", (dx, dy_closed - 0.016, z_apron), (0.11, 0.010, 0.014), brass, bevel=0.002)
        if s == -1:
            dr_box = add_beveled_box("Left Drawer Box", (dx, dy_closed + 0.21, z_apron - 0.005), (dr_w - 0.028, 0.40, dr_h - 0.012), walnut, bevel=0.002)
            for fr, slide in [(1, 0.0), (2, 0.0), (3, -0.24), (4, 0.0)]:
                scene.frame_set(fr)
                dr.location.y = dy_closed + slide
                pull.location.y = dy_closed - 0.016 + slide
                dr_box.location.y = dy_closed + 0.21 + slide
                dr.keyframe_insert("location", frame=fr)
                pull.keyframe_insert("location", frame=fr)
                dr_box.keyframe_insert("location", frame=fr)

    # Four tapered solid-walnut legs with turned aged-brass ferrules
    leg_h = h - t_top - 0.065
    for sx in (-1, 1):
        for sy in (-1, 1):
            lx = sx * (w * 0.5 - ix)
            ly = sy * (dep * 0.5 - iy)
            add_cylinder(f"Leg_{sx}_{sy}", (lx, ly, 0.065 + leg_h * 0.5), r_leg * 0.68, r_leg, leg_h, walnut)
            add_cylinder(f"Brass_Ferrule_{sx}_{sy}", (lx, ly, 0.0325), r_leg * 0.62, r_leg * 0.68, 0.065, brass)

    # Espresso leather desk mat, minimalist 27-inch studio display, low-profile keyboard & stoneware mug
    add_beveled_box("Leather Desk Mat", (0.0, -0.14, h + 0.0025), (0.82, 0.36, 0.005), leather, bevel=0.002)
    add_beveled_box("Display Base", (0.0, 0.11, h + 0.004), (0.20, 0.16, 0.008), aluminum, bevel=0.002)
    add_beveled_box("Display Neck", (0.0, 0.14, h + 0.125), (0.082, 0.012, 0.24), aluminum, bevel=0.002)
    add_beveled_box("Display Chassis", (0.0, 0.11, h + 0.345), (0.625, 0.016, 0.365), aluminum, bevel=0.003)
    add_beveled_box("Display Bezel", (0.0, 0.100, h + 0.345), (0.616, 0.004, 0.356), obsidian, bevel=0.001)
    glass_obj = add_beveled_box("Display Glass", (0.0, 0.097, h + 0.345), (0.598, 0.002, 0.338), screen_mat, bevel=0.0)
    for p in glass_obj.data.polygons:
        p.use_smooth = False
    add_beveled_box("Keyboard Chassis", (-0.04, -0.15, h + 0.012), (0.31, 0.115, 0.014), obsidian, bevel=0.002)
    add_beveled_box("Keyboard Keybed", (-0.04, -0.15, h + 0.020), (0.292, 0.098, 0.006), make_simple_material("Charcoal PBT", (0.09, 0.095, 0.10), 0.65), bevel=0.001)
    add_beveled_box("Trackpad", (0.21, -0.15, h + 0.009), (0.13, 0.11, 0.007), obsidian, bevel=0.002)
    add_cylinder("Brass Pen", (-0.31, -0.22, h + 0.009), 0.005, 0.0045, 0.14, brass, segs=18).rotation_euler = (0.0, math.radians(90), math.radians(14))
    add_cylinder("Stoneware Mug", (0.54, -0.06, h + 0.046), 0.036, 0.040, 0.092, ceramic, segs=32)
    add_cylinder("Coffee Surface", (0.54, -0.06, h + 0.088), 0.034, 0.034, 0.006, make_simple_material("Espresso", (0.025, 0.012, 0.006), 0.12), segs=28)

    # Warm sunlit studio lighting (afternoon window key with mullion gobo shadow + soft daylight bounce)
    world = scene.world or bpy.data.worlds.new("Studio Room World")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.32, 0.30, 0.27, 1.0)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.35

    # Architectural window mullion gobo far off-camera left so golden sunlight rakes in soft geometric bars
    for m_idx, mz in enumerate((0.95, 1.85)):
        add_beveled_box(f"WindowMullionH_{m_idx}", (-3.45, -0.55, mz), (0.06, 3.2, 0.07), obsidian, bevel=0.0)
    add_beveled_box("WindowMullionV", (-3.45, -0.45, 1.40), (0.06, 0.07, 2.8), obsidian, bevel=0.0)

    sun_d = bpy.data.lights.new("Afternoon Window Sun", type="SUN")
    sun_d.energy = 6.2
    sun_d.color = (1.0, 0.84, 0.64)
    sun_d.angle = math.radians(1.6)
    sun = bpy.data.objects.new("Afternoon Window Sun", sun_d)
    sun.location = (-3.8, -1.6, 2.15)
    aim_object(sun, (0.15, 0.20, 0.72))
    scene.collection.objects.link(sun)

    key_d = bpy.data.lights.new("Window Softbox", type="AREA")
    key_d.shape = "RECTANGLE"
    key_d.size = 2.2
    key_d.size_y = 1.9
    key_d.energy = 165.0
    key_d.color = (1.0, 0.94, 0.87)
    key = bpy.data.objects.new("Window Softbox", key_d)
    key.location = (-2.35, -0.75, 1.75)
    aim_object(key, (0.0, 0.0, 0.72))
    scene.collection.objects.link(key)

    fill_d = bpy.data.lights.new("Warm Room Bounce", type="AREA")
    fill_d.shape = "RECTANGLE"
    fill_d.size = 2.4
    fill_d.size_y = 1.6
    fill_d.energy = 42.0
    fill_d.color = (0.94, 0.96, 1.0)
    fill = bpy.data.objects.new("Warm Room Bounce", fill_d)
    fill.location = (1.95, -1.85, 1.55)
    aim_object(fill, (0.0, 0.0, 0.72))
    scene.collection.objects.link(fill)

    # 4 Synchronized Perspective Cameras keyframed cleanly on frames 1..4 (Frame 4 = 135mm architectural elevation!)
    cam_d = bpy.data.cameras.new("StudioCam")
    cam_d.type = "PERSP"
    cam_d.sensor_width = 36.0
    cam = bpy.data.objects.new("StudioCam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    shots = [
        (1, (0.58, -2.55, 1.16), (-0.02, 0.08, 0.72), 45.0),
        (2, (-1.18, -0.78, 0.86), (-0.64, -0.26, 0.70), 68.0),
        (3, (1.12, -1.48, 1.58), (-0.14, -0.06, 0.71), 42.0),
        (4, (0.0, -5.80, 0.64), (0.0, 0.0, 0.62), 110.0),
    ]
    for fr, loc, tgt, lens in shots:
        scene.frame_set(fr)
        cam.location = loc
        aim_object(cam, tgt)
        cam_d.lens = lens
        cam.keyframe_insert("location", frame=fr)
        cam.keyframe_insert("rotation_euler", frame=fr)
        cam_d.keyframe_insert("lens", frame=fr)

    scene.frame_set(1)
    bpy.context.view_layer.update()
    print(f"Built {cfg['name']} ({d['width']}x{d['depth']}x{d['height']} mm) with 4 synchronized views.")
    return scene


if __name__ == "__main__":
    spec_data = DEFAULT_SPEC
    out_dir = None
    if "--" in sys.argv:
        extra = sys.argv[sys.argv.index("--") + 1 :]
        if "--spec" in extra:
            spec_path = extra[extra.index("--spec") + 1]
            spec_data = json.loads(Path(spec_path).read_text(encoding="utf-8"))
        if "--out" in extra:
            out_dir = Path(extra[extra.index("--out") + 1])
    sc = build_scene(spec_data)
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        sc.render.resolution_x = 1280
        sc.render.resolution_y = 960
        for fr in (1, 2, 3, 4):
            sc.frame_set(fr)
            sc.render.filepath = str(out_dir / f"desk_view_{fr:02d}.png")
            bpy.ops.render.render(write_still=True)
