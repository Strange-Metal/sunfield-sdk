"""Reference-to-3D reconstruction pipeline on Sunfield.

Demonstrates the closed-loop workflow popularized by AI-directed scene reconstructions:
  1. Upload a reference frame of an architectural room.
  2. Solve the 6-DoF camera + focal length from metric 2D-to-3D correspondences (solve_camera_pnp).
  3. Rectify an oblique wall tile crop into a flat frontal template (rectify_quad_crop).
  4. Render matte clay + crease/silhouette edge conditioning passes for I2I / I23D models.
  5. Clean a raw AI-generated prop mesh (compress back depth, strip backfaces, metric scale, ground pivot).
  6. Inspect with reference_image comparison (side_by_side, overlay, diff + SSIM & edge-IoU telemetry).
  7. Fork the locked scene into parallel lighting variants (fork) and render final Cycles OptiX AgX frames.
  8. Export production assets for Unreal Engine 5 (.fbx) and NVIDIA Isaac Sim (.usdz) + camera JSON.

Usage:
    export SUNFIELD_API_KEY="sunfield_sk_..."
    uv run --with sunfield python examples/reference_to_3d_pipeline.py --out ./out_recon
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from sunfield import Sunfield


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a Reference-to-3D reconstruction pipeline on Sunfield.")
    parser.add_argument("--base-url", default=os.environ.get("SUNFIELD_BASE_URL", "https://sunfield.dev"))
    parser.add_argument("--api-key", default=os.environ.get("SUNFIELD_API_KEY", ""))
    parser.add_argument("--out", default="./out_recon", help="Output directory for renders, comparisons, and exports.")
    args = parser.parse_args()

    if not args.api_key:
        raise SystemExit("Set SUNFIELD_API_KEY (or pass --api-key) before running.")

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    with Sunfield(api_key=args.api_key, base_url=args.base_url) as sf:
        # 1. Generate a clean synthetic target "film frame" inside a reference session so the script is self-contained.
        with sf.sessions.create(preset="empty", label="ref_ground_truth") as ref_sess:
            ref_res = ref_sess.exec(
                """
import math, bpy, bmesh
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

scene = bpy.context.scene
scene.render.resolution_x = 960
scene.render.resolution_y = 540
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'

def _mat(name, color, rough=0.65, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (*color, 1.0)
    bsdf.inputs['Roughness'].default_value = rough
    bsdf.inputs['Metallic'].default_value = metal
    return m

m_tile = _mat('EnnisConcrete', (0.34, 0.33, 0.29), rough=0.82)
m_floor = _mat('WarmTileFloor', (0.26, 0.21, 0.16), rough=0.58)
m_prop = _mat('HeroSculpt', (0.42, 0.28, 0.18), rough=0.45)

# Metric room tiled in 0.406 m (16-inch Ennis textile block) modules
BLOCK = 0.406
bpy.ops.mesh.primitive_plane_add(size=10.0, location=(2.0, 2.0, 0.0))
bpy.context.active_object.data.materials.append(m_floor)

# Back wall at y = 3.248 m (8 blocks deep), 10 blocks wide x 6 blocks tall
for ix in range(10):
    for iz in range(6):
        cx = (ix + 0.5) * BLOCK
        cz = (iz + 0.5) * BLOCK
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, 3.248, cz))
        b = bpy.context.active_object
        b.scale = (BLOCK * 0.96, 0.08, BLOCK * 0.96)
        b.data.materials.append(m_tile)

# Side pillar at x = 0.812 m, y = 1.624 m
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.812, 1.624, 1.218))
p = bpy.context.active_object
p.scale = (0.406, 0.406, 2.436)
p.data.materials.append(m_tile)

# Hero tabletop pedestal + prop at (2.2, 2.0, 0.0)
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(2.2, 2.0, 0.40))
ped = bpy.context.active_object
ped.scale = (0.70, 0.50, 0.80)
ped.data.materials.append(m_prop)

# Practical warm sodium key + cool cyan window fill
bpy.ops.object.light_add(type='AREA', location=(2.9, 1.1, 2.2))
k = bpy.context.active_object
k.data.energy = 260.0
k.data.color = (1.0, 0.72, 0.42)
k.data.size = 1.1
k.rotation_euler = (math.radians(52), 0.0, math.radians(38))

bpy.ops.object.light_add(type='AREA', location=(0.2, 2.4, 1.8))
f = bpy.context.active_object
f.data.energy = 110.0
f.data.color = (0.45, 0.72, 1.0)
f.data.size = 1.4
f.rotation_euler = (math.radians(72), 0.0, math.radians(-68))

# True film camera (35 mm lens on 36 mm sensor)
cam_data = bpy.data.cameras.new('FilmCam')
cam_data.lens = 35.0
cam_data.sensor_width = 36.0
cam_data.sensor_fit = 'HORIZONTAL'
cam = bpy.data.objects.new('FilmCam', cam_data)
scene.collection.objects.link(cam)
cam.location = Vector((2.65, -0.85, 1.28))
cam.rotation_euler = (Vector((1.85, 2.6, 1.15)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
scene.camera = cam
bpy.context.view_layer.update()

# Record 8 known metric corner correspondences + 4 corners of one oblique wall tile
pts_3d = [
    [0.0, 3.208, 0.0],
    [4.06, 3.208, 0.0],
    [4.06, 3.208, 2.436],
    [0.0, 3.208, 2.436],
    [0.609, 1.421, 0.0],
    [1.015, 1.421, 0.0],
    [1.015, 1.421, 2.436],
    [1.85, 1.75, 0.80],
    [2.55, 1.75, 0.80],
]
pts_2d = []
for pt in pts_3d:
    co = world_to_camera_view(scene, cam, Vector(pt))
    pts_2d.append([round(co.x * 960.0, 2), round((1.0 - co.y) * 540.0, 2)])

# Tile (ix=4, iz=2) front-face corners for oblique perspective rectification
tile_corners_3d = [
    [4 * BLOCK, 3.208, 3 * BLOCK],
    [5 * BLOCK, 3.208, 3 * BLOCK],
    [5 * BLOCK, 3.208, 2 * BLOCK],
    [4 * BLOCK, 3.208, 2 * BLOCK],
]
tile_corners_2d = []
for pt in tile_corners_3d:
    co = world_to_camera_view(scene, cam, Vector(pt))
    tile_corners_2d.append([round(co.x * 960.0, 2), round((1.0 - co.y) * 540.0, 2)])

print('CORR_JSON:' + __import__('json').dumps({'pts_3d': pts_3d, 'pts_2d': pts_2d, 'tile_2d': tile_corners_2d}))
""",
                timeout_s=60.0,
            )
            assert ref_res.ok, ref_res.traceback
            corr_line = next(ln for ln in ref_res.stdout.splitlines() if ln.startswith("CORR_JSON:"))
            corr = json.loads(corr_line.split("CORR_JSON:", 1)[1])

            ref_insp = ref_sess.inspect(
                views=["camera"], passes=["rgb"], resolution=(960, 540), engine="cycles", cycles_samples=24
            )
            saved_ref = ref_insp.save_all(sf, out_dir / "reference")
            ref_png = saved_ref[0]
            print(f"[1/6] Reference frame saved: {ref_png}")

        # 2. Reconstruction session: upload reference frame, solve camera via PnP, rectify oblique tile, clean AI prop
        with sf.sessions.create(preset="empty", label="recon_workspace") as sess:
            sess.upload_file(ref_png, filename="refs/reference_room.png")

            setup_code = f"""
import math, json, bpy, bmesh
from mathutils import Vector

corr = {json.dumps(corr)}

# A. Solve 6-DoF camera + unknown focal length directly from metric 2D-to-3D correspondences
solved = solve_camera_pnp(
    corr['pts_3d'],
    corr['pts_2d'],
    (960, 540),
    focal_mm=None,
    apply_to_camera='SolvedFilmCam',
    set_active=True,
    set_render_resolution=True,
)
print('PNP_JSON:' + json.dumps(solved))

# B. Rectify oblique wall tile into a flat frontal template ready for I2I / I23D
rect = rectify_quad_crop('refs/reference_room.png', corr['tile_2d'], 'rectified/tile_frontal.png', size=(512, 512))
print('RECT_JSON:' + json.dumps(rect))

# C. Assemble metric blockout room + simulate importing a raw thick-backed AI-generated relief tile & prop
scene = bpy.context.scene
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'

def _mat(name, color, rough=0.65):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (*color, 1.0)
    bsdf.inputs['Roughness'].default_value = rough
    return m

m_tile = _mat('ReconConcrete', (0.34, 0.33, 0.29), rough=0.82)
m_floor = _mat('ReconFloor', (0.26, 0.21, 0.16), rough=0.58)
m_prop = _mat('RawTripoGlossy', (0.42, 0.28, 0.18), rough=0.05)

BLOCK = 0.406
bpy.ops.mesh.primitive_plane_add(size=10.0, location=(2.0, 2.0, 0.0))
bpy.context.active_object.data.materials.append(m_floor)

for ix in range(10):
    for iz in range(6):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=((ix + 0.5) * BLOCK, 3.248, (iz + 0.5) * BLOCK))
        b = bpy.context.active_object
        b.scale = (BLOCK * 0.96, 0.08, BLOCK * 0.96)
        b.data.materials.append(m_tile)

bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.812, 1.624, 1.218))
p = bpy.context.active_object
p.scale = (0.406, 0.406, 2.436)
p.data.materials.append(m_tile)

# Simulate a raw AI-generated prop: wrong scale (2.5m), floating at z=3m, invented deep back, plastic roughness=0.05
bpy.ops.mesh.primitive_cube_add(size=2.5, location=(0.0, 0.0, 3.0))
raw_prop = bpy.context.active_object
raw_prop.name = 'TripoHeroProp'
raw_prop.data.materials.append(m_prop)

# D. One-call AI mesh surgery: scale to exact measured WxDxH (0.70 x 0.50 x 0.80 m), ground pivot z=0, clamp roughness
clean_report = clean_ai_mesh(
    raw_prop,
    target_size_m=(0.70, 0.50, 0.80),
    ground_pivot=True,
    center_xy=True,
    roughness_clamp=(0.35, 0.90),
)
raw_prop.location = (2.2, 2.0, 0.0)
print('CLEAN_JSON:' + json.dumps(clean_report))

# Practical lighting
bpy.ops.object.light_add(type='AREA', location=(2.9, 1.1, 2.2))
k = bpy.context.active_object
k.data.energy = 260.0
k.data.color = (1.0, 0.72, 0.42)
k.data.size = 1.1
k.rotation_euler = (math.radians(52), 0.0, math.radians(38))

bpy.ops.object.light_add(type='AREA', location=(0.2, 2.4, 1.8))
f = bpy.context.active_object
f.data.energy = 110.0
f.data.color = (0.45, 0.72, 1.0)
f.data.size = 1.4
f.rotation_euler = (math.radians(72), 0.0, math.radians(-68))

cam_meta = export_cameras_json('exports/cameras.json')
print('CAMS_JSON:' + json.dumps(cam_meta))
"""
            ex = sess.exec(setup_code, timeout_s=60.0)
            assert ex.ok, ex.traceback
            for ln in ex.stdout.splitlines():
                if ln.startswith(("PNP_JSON:", "CLEAN_JSON:")):
                    print("[2/6]", ln[:220])

            # 3. Conditioning passes (clay + edges + depth + normals) + Reference-Matched comparison
            insp = sess.inspect(
                views=["camera"],
                passes=["rgb", "clay", "edges", "depth", "normals"],
                resolution=(960, 540),
                engine="cycles",
                cycles_samples=16,
                reference_image="refs/reference_room.png",
                reference_compare=["side_by_side", "overlay", "diff"],
            )
            assert insp.ok, insp.error
            insp.save_all(sf, out_dir / "inspect_match")
            print("[3/6] Reference alignment metrics:", json.dumps(insp.reference_match))

            # 4. Fork into 2 parallel lookdev variants (warm amber vs noir teal)
            children = sess.fork(count=2)
            try:
                children[0].exec("bpy.data.lights[0].color = (1.0, 0.55, 0.22); bpy.data.lights[0].energy = 380.0")
                children[1].exec("bpy.data.lights[0].color = (0.25, 0.85, 1.0); bpy.data.lights[0].energy = 340.0")
                for idx, child in enumerate(children):
                    var_insp = child.inspect(views=["camera"], passes=["rgb"], resolution=(640, 360), engine="cycles", cycles_samples=12)
                    var_insp.save_all(sf, out_dir / f"lookdev_variant_{idx + 1}")
                print("[4/6] Parallel lighting lookdev variants saved via fork(2)")
            finally:
                for child in children:
                    child.close()

            # 5. Export production scenes for Isaac Sim (.usdz), Unreal Engine 5 (.fbx), and Web (.glb)
            usdz_path = sess.export(out_dir / "exports/room_isaac.usdz", format="usdz", target_engine="isaac")
            fbx_path = sess.export(out_dir / "exports/room_unreal.fbx", format="fbx", target_engine="unreal")
            glb_path = sess.export(out_dir / "exports/room_web.glb", format="glb")
            print(f"[5/6] Exported: {usdz_path} ({usdz_path.stat().st_size} B), {fbx_path} ({fbx_path.stat().st_size} B), {glb_path} ({glb_path.stat().st_size} B)")
            print("[6/6] Done! Inspect outputs under:", out_dir.resolve())


if __name__ == "__main__":
    main()
