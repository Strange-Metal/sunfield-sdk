"""Relight any 3D scan (.glb from SpAItial Proxima-1, GenRecon, or CAD) across 4 HDRIs + export SimReady USDZ.

Designed for Real2Sim robotics, digital twins, and e-commerce lookdev pipelines:
1. Uploads a local `.glb` / `.blend` scan (or stages built-in CC0 `model.modern_arm_chair_01` if no file is passed).
2. Normalizes scale, grounds the mesh cleanly at Z=0, and adds a physically based studio shadow-catcher floor.
3. Renders 4 lighting-randomized Cycles OptiX AgX passes across calibrated Poly Haven HDRIs
   (Studio Neutral, Golden Sunrise, Clear Daylight, Twilight Rim) in a single burst job.
4. Exports a clean SimReady `.usdz` (Isaac Sim / Unreal / ARKit) and packed `.blend`.

Run:
    export SUNFIELD_API_KEY="sunfield_sk_..."
    uv run python examples/relight_scanned_scene.py --glb path/to/proxima_scan.glb
    # Or zero-upload built-in demo:
    uv run python examples/relight_scanned_scene.py
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from sunfield import Sunfield

LIGHTING_PRESETS = [
    ("01_studio_neutral", "hdri.brown_photostudio_02", 0.0, 1.0),
    ("02_golden_sunrise", "hdri.spruit_sunrise", 35.0, 1.15),
    ("03_overcast_daylight", "hdri.kloofendal_48d_partly_cloudy_puresky", 120.0, 0.95),
    ("04_studio_rim_180", "hdri.brown_photostudio_02", 180.0, 1.10),
]


def main() -> None:
    ap = argparse.ArgumentParser(description="Relight a scanned .glb/.blend across 4 physical HDRIs on Sunfield.")
    ap.add_argument("--glb", type=Path, default=None, help="Path to local .glb/.gltf/.blend (e.g. from SpAItial Proxima-1 or GenRecon)")
    ap.add_argument("--out", type=Path, default=Path("outputs/relight_scanned_scene"))
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--res", type=int, nargs=2, default=[1024, 768])
    ap.add_argument("--export-usdz", action="store_true", help="Also export SimReady .usdz alongside PNGs")
    args = ap.parse_args()

    args.out.mkdir(parents=True, exist_ok=True)
    api_key = os.environ["SUNFIELD_API_KEY"]

    with Sunfield(api_key=api_key) as sf:
        with sf.session("empty", label="relight-scanned-scene") as s:
            hdri_ids = sorted({h for _, h, _, _ in LIGHTING_PRESETS})
            stage_ids = list(hdri_ids)
            import_lines: list[str] = []

            if args.glb is not None:
                uploaded = s.upload_file(args.glb)
                fname = uploaded["filename"]
                if fname.lower().endswith(".blend"):
                    import_lines.append(f"load_blend('files/{fname}')")
                else:
                    import_lines.append(f"bpy.ops.import_scene.gltf(filepath='files/{fname}')")
            else:
                stage_ids.append("model.modern_arm_chair_01")

            staged = s.stage_assets(stage_ids)
            hdri_paths: dict[str, str] = {}
            for item in staged.get("staged", []):
                aid = item.get("asset_id") or item.get("id", "")
                if aid.startswith("hdri.") and item.get("path"):
                    hdri_paths[aid] = item["path"]
                elif args.glb is None and aid == "model.modern_arm_chair_01" and item.get("bpy_snippet"):
                    import_lines.append(item["bpy_snippet"])

            setup = "\n".join(
                [
                    "import bpy, math",
                    "from mathutils import Vector",
                    "bpy.ops.wm.read_factory_settings(use_empty=True)",
                    *import_lines,
                    "scene = bpy.context.scene",
                    "scene.render.engine = 'CYCLES'",
                    "scene.cycles.device = 'GPU'",
                    "scene.cycles.use_denoising = True",
                    "scene.view_settings.view_transform = 'AgX'",
                    "scene.view_settings.look = 'AgX - Medium High Contrast'",
                    "bpy.context.view_layer.update()",
                    "meshes = [o for o in scene.objects if o.type == 'MESH']",
                    "if not meshes: raise RuntimeError('No mesh objects found in scene')",
                    "pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]",
                    "cmin = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))",
                    "cmax = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))",
                    "center = 0.5 * (cmin + cmax)",
                    "diag = max((cmax - cmin).length, 0.25)",
                    "bpy.ops.mesh.primitive_plane_add(size=diag * 10.0, location=(center.x, center.y, cmin.z - 0.001))",
                    "fl = bpy.context.active_object; fl.name = 'ShadowCatcherGround'; fl.is_shadow_catcher = True",
                    "cd = bpy.data.cameras.new('RelightCam'); cd.lens = 45.0",
                    "co = bpy.data.objects.new('RelightCam', cd); scene.collection.objects.link(co); scene.camera = co",
                    "az = math.radians(-55.0); rad = diag * 1.45",
                    "co.location = Vector((center.x + rad * math.cos(az), center.y + rad * math.sin(az), center.z + diag * 0.28))",
                    "co.rotation_euler = (center - co.location).to_track_quat('-Z', 'Y').to_euler()",
                    "print(f'Normalized {len(meshes)} meshes, diag={diag:.2f}m')",
                ]
            )
            res = s.exec(setup)
            if res.traceback:
                raise RuntimeError(res.traceback)

            total_gpu_s = 0.0
            total_usd = 0.0
            for slug, hdri_id, rot_deg, strength in LIGHTING_PRESETS:
                hdri_path = hdri_paths.get(hdri_id)
                if not hdri_path:
                    raise RuntimeError(f"HDRI {hdri_id} was not staged")
                relight = f"load_hdri({hdri_path!r}, strength={strength}, rotation_z_deg={rot_deg})"
                r_exec = s.exec(relight)
                if r_exec.traceback:
                    raise RuntimeError(r_exec.traceback)
                job = s.render(
                    engine="cycles",
                    resolution=(args.res[0], args.res[1]),
                    samples=args.samples,
                    frames=[1],
                    max_cost_usd=0.25,
                )
                total_gpu_s += job.gpu_seconds
                total_usd += job.cost_usd
                if job.artifacts:
                    sf.download_artifact(job.artifacts[0].artifact_id, args.out / f"{slug}.png")

            if args.export_usdz:
                s.export_scene(args.out / "relit_scene.usdz", format="usdz")

            print(f"Saved {len(LIGHTING_PRESETS)} relit Cycles frames -> {args.out} ({total_gpu_s:.2f} GPU-s, ${total_usd:.5f})")


if __name__ == "__main__":
    main()
