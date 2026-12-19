# Sunfield SDK, Remote MCP & SunfieldBench
[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-strange-metal-sunfield-sdk-fdeaaa9a/badge.svg)](https://www.tensorblock.co/mcp/servers/github-strange-metal-sunfield-sdk-fdeaaa9a)


[![Strange-Metal/sunfield-sdk MCP server](https://glama.ai/mcp/servers/Strange-Metal/sunfield-sdk/badges/score.svg)](https://glama.ai/mcp/servers/Strange-Metal/sunfield-sdk)
[![Sunfield — Headless Blender GPU Sandboxes & Cycles OptiX Rendering MCP connector – tool definition quality and endpoint health on Glama](https://glama.ai/mcp/connectors/dev.sunfield/sunfield/badges/score.svg)](https://glama.ai/mcp/connectors/dev.sunfield/sunfield)
[![Hugging Face Space](https://img.shields.io/badge/Hugging%20Face-Interactive%20Demo-ffd21e?logo=huggingface&logoColor=black)](https://huggingface.co/spaces/christianengel/sunfield-3d-to-real-demo)
[![Hugging Face Dataset](https://img.shields.io/badge/Hugging%20Face-Benchmark%20Dataset-blue?logo=huggingface&logoColor=white)](https://huggingface.co/datasets/christianengel/sunfield-3d-to-real-benchmark)

**Cloud 3D runtime for autonomous AI agents: *"E2B / Browserbase for Blender."***

Sunfield ([sunfield.dev](https://sunfield.dev) · [Zero-Signup 20-Colorway Demo](https://sunfield.dev/play) · [Alexandria 48 BC WebGL + Cycles](https://sunfield.dev/alexandria) · [Browser Studio](https://sunfield.dev/dashboard#studio) · [`/facts.json`](https://sunfield.dev/facts.json)) runs warm, isolated headless **Blender 5.2.5 LTS** GPU sandboxes over **Streamable HTTP Remote MCP** (`https://sunfield.dev/mcp`, OAuth 2.1, **18 tools**) and a typed **Python SDK**: `2.4 ms` stateful `bpy` execution, sub-second crash recovery, multi-view EEVEE/Cycles AOV + `BVHTree` collision + `reference_image` SSIM/Edge-IoU inspection, `solve_camera_pnp` & `clean_ai_mesh`, 149 CC0 Poly Haven assets, non-destructive `.blend`/`.glb`/Unreal `.fbx`/Isaac Sim `.usdz` export, and metered Cycles OptiX rendering behind hard `max_cost_usd` caps. ([240 Pure Cycles 1080p frames for $1.31 with Persistent BVH](https://sunfield.dev/blog/blender-5-2-cycles-persistent-data-240-frame-flythrough) · [Running Codex & Astra 6.3 Blender agents on cloud GPUs](https://sunfield.dev/blog/running-codex-astra-blender-4k-renders-on-cloud-gpus) · [Why sandboxed cloud MCP beats local desktop add-ons](https://sunfield.dev/blog/sandboxed-cloud-blender-mcp-vs-local-desktop-addon) · [4-colorway SKU swatch example](examples/four_colorway_swatch_sheet.py).)

![Parametric Tobacco Walnut and Aged Brass Studio Desk: 4 synchronized Blender 5.2 Cycles views rendered on Sunfield RTX 3090 in 12.39 GPU-s ($0.00496)](skills/parametric-furniture-studio/assets/walnut-desk-4views.jpg)
*Standalone Codex & Claude Code skill ([`skills/parametric-furniture-studio/`](skills/parametric-furniture-studio/)): verifies ergonomic clearances and Euler-Bernoulli beam sag in pure Python, then renders all 4 synchronized `1280×960 @ 96 spp` Cycles OptiX views from one `.blend` on Sunfield RTX 3090 in **`12.39 GPU-s` (`$0.00496`, 29 s end-to-end)**.*

![240 Pure Cycles 1080p Frames of the Great Library of Alexandria (48 BC) for $1.31 With Persistent BVH](assets/alexandria-cycles-persistent-data-og.jpg)
*Great Library of Alexandria 48 BC ([interactive Three.js walkthrough + 1080p24 Cycles MP4](https://sunfield.dev/alexandria) · [`examples/alexandria_48bc/`](examples/alexandria_48bc/) · [engineering benchmark](https://sunfield.dev/blog/blender-5-2-cycles-persistent-data-240-frame-flythrough)): 19,263 papyrus scrolls, cast-bronze armillary sphere, `f/1.8` optical rack focus, and Pharos lighthouse rendered in pure Cycles OptiX (`240f @ 1920×1080`, **`3,272.2 GPU-s` / `$1.3089`**, `12.9 GPU-s/frame` steady via `use_persistent_data = True`).*

![Flicker-Free 3D Depth Conditioning Pipeline: Cycles OptiX RGB, Global p1..p99 Depth, and Three-Anchor Wan 2.1 VACE 14B](assets/wan-vace-depth-guide-og.jpg)
*50° furniture SKU orbit ([`examples/furniture_lifestyle_orbit.py`](examples/furniture_lifestyle_orbit.py)): Three-Anchor (`F0+F40+F80`) + global `p1..p99` 3D depth hits **`91/100` blind orbit accuracy** and **`83/100` overall** for **`$0.36` raw GPU compute**.*

![Midnight Rangefinder: Roasted Walnut Tungsten vs. Stateful Nordic Slate Concrete Edit in One Session](assets/midnight-rangefinder-pair.jpg)
*60-second out-of-the-box quickstart ([`examples/midnight_rangefinder.py`](examples/midnight_rangefinder.py), [`/skill.md`](https://sunfield.dev/skill.md)): two `1280×1600 @ 96 spp` Cycles OptiX studio renders inside one persistent session (`130 ms` build + `80 ms` stateful relight, **43 s total, `$0.0155` billed**, zero local Blender install, zero uploaded files).*

![One Blender 5.2 Scene to Unreal FBX, NVIDIA Isaac Sim USDZ, and glTF](assets/deckard-multi-engine-export-og.jpg)
*1,140-object anamorphic interior built & rendered end-to-end on Sunfield Blender 5.2: **5 native 4K stills @ 256 spp for $0.3143**, **240-frame 10 s dolly MP4 for $0.9144** (`0.8%` probe error), plus Unreal `.fbx` (`63 MB`), Isaac Sim `.usdz` (`59 MB`), and `.glb` (`99 MB`) exports ([full breakdown](https://sunfield.dev/guides/reference-to-3d-pipeline)).*

![Sunfield Multi-Lighting Product Studio Cycles OptiX Proof](assets/proof-product-studio.jpg)
*One 4K product model branched via `fork()` across three studio lighting setups on Sunfield Cycles OptiX AgX.*

![Sunfield Ground-Truth 4-Pass AOV Proof](assets/proof-aovs-4pass.jpg)
*Frame-aligned ground truth from one headless camera pose: Cycles OptiX RGB · Wireframe · World normals · Linear Z-depth.*

---

## 10-Second Setup: Hosted Remote MCP (No Local Blender or GPU)

Every new account starts with **$1.00 in free GPU credits** (~2,500 Cycles OptiX GPU-seconds, no credit card required).

### Claude Code (1-Command OAuth 2.1)
```bash
claude mcp add --transport http sunfield https://sunfield.dev/mcp
```
Claude Code discovers OAuth 2.1 + PKCE automatically, opens a browser tab to claim your free credits, and exposes all **18 native MCP tools** (`sunfield_create_session`, `sunfield_exec`, `sunfield_inspect`, `sunfield_fork`, `sunfield_export`, `sunfield_fetch_file`, `sunfield_render`, `sunfield_search_assets`, `sunfield_stage_assets`, `sunfield_import_asset`, `sunfield_stash`, `sunfield_topup`, etc.).

### Cursor, Windsurf, or VS Code (`mcp.json`)
```json
{
  "mcpServers": {
    "sunfield": {
      "url": "https://sunfield.dev/mcp"
    }
  }
}
```

### Local STDIO Bridge (`sunfield-mcp`)
For MCP hosts that only support STDIO transport:
```bash
export SUNFIELD_API_KEY="sunfield_sk_..."  # claim at https://sunfield.dev/login
uvx sunfield-mcp
```

Or run the official non-root Docker image built from the repository root [`Dockerfile`](Dockerfile):
```bash
docker build -t sunfield-mcp .
docker run --rm -i -e SUNFIELD_API_KEY="sunfield_sk_..." sunfield-mcp
```

---

## Python SDK Quickstart (`sdk/python/`)

```bash
uv add sunfield
export SUNFIELD_API_KEY="sunfield_sk_..."  # $1.00 free at https://sunfield.dev/login
```

```python
import os
from sunfield import Sunfield

with Sunfield(api_key=os.environ["SUNFIELD_API_KEY"]) as sf:
    with sf.sessions.create(preset="studio") as s:
        s.stage_assets(["hdri.brown_photostudio_01"])
        s.exec(
            "load_hdri('assets/hdri.brown_photostudio_01/brown_photostudio_01_2k.hdr', strength=1.2)\n"
            "bpy.ops.mesh.primitive_torus_add(location=(0, 0, 0.45), major_radius=0.45, minor_radius=0.14)"
        )

        # Sub-second visual + exact BVHTree spatial feedback
        check = s.inspect(views=["camera", "iso_3q"], passes=["rgb", "depth", "normals"])
        assert check.telemetry["collisions"] == []

        # Metered Cycles OptiX render behind a hard dollar ceiling
        render = s.render(
            engine="cycles",
            samples=64,
            resolution=(1920, 1080),
            aov_passes=["rgb", "depth", "normals"],
            max_cost_usd=0.05,
        )
        render.save_all(sf, "./outputs/hero")
        print(f"Rendered in {render.actual_gpu_s:.2f}s (${render.actual_cost_usd:.5f})")
```

---

## Agent Skills (`skills/`) & Runnable Examples (`examples/`)
- [`skills/parametric-furniture-studio/`](skills/parametric-furniture-studio/): Standalone Codex & Claude Code skill for designing custom millimeter-accurate furniture from one JSON spec, verifying ergonomic clearances & timber beam sag in stdlib Python, and rendering 4 synchronized Blender 5.2 Cycles views (room hero, joinery macro, open cable-trough/drawer cutaway, orthographic elevation) locally or on Sunfield cloud GPUs.
- [`examples/relight_scanned_scene.py`](examples/relight_scanned_scene.py): Real2Sim & 3D scan relighting pipeline — upload any metric-scale `.glb`/`.blend` (e.g., from **SpAItial Proxima-1**, **GenRecon**, or CAD) or run zero-upload on a built-in CC0 chair, normalize and ground it on a shadow-catcher floor, render 4 calibrated Poly Haven HDRI lighting sweeps in Cycles OptiX AgX, and optionally export a SimReady `.usdz` for Isaac Sim / Unreal / ARKit.
- [`examples/four_colorway_swatch_sheet.py`](examples/four_colorway_swatch_sheet.py): Zero-upload 4-colorway furniture studio swatch batch (`Natural Linen`, `Deep Forest Velvet`, `Cognac Saddle Leather`, `Charcoal Slate Bouclé`) on a seamless shadow-catcher sweep (`7.6 GPU-s`, `$0.00304` billed on RTX 3090).
- [`examples/three_anchor_video_conditioning.py`](examples/three_anchor_video_conditioning.py): Zero-upload companion script for our [3D-to-Real Video solution](https://sunfield.dev/solutions/3d-to-real-video) — builds a vaulted poolside colonnade (or loads your `--scene .blend/.glb`) and renders an 81-frame `832x480` Cycles sequence plus start/mid/end (`f01, f41, f81`) `720p` keyframes and a `vace_manifest.json` for Three-Anchor Wan 2.1 VACE 14B.
- [`examples/sutro_swimmer_aovs.py`](examples/sutro_swimmer_aovs.py): Companion Blender 5.2.5 LTS script for our [Sutro Baths Cycles vs. 3D-conditioned AI breakdown](https://sunfield.dev/blog/sutro-baths) — strips 42-vert GLTF bone-widget `Icosphere`s, builds a Blender 5.2 safe compositor, and renders aligned `1920×1080` Cycles OptiX RGB + depth + normals AOVs in one job (`14.8 s`, `$0.0045` billed).
- [`examples/furniture_lifestyle_orbit.py`](examples/furniture_lifestyle_orbit.py): Zero-upload companion script for our [3D-to-Real Video Pilot](https://sunfield.dev/solutions/3d-to-real-video) — stages CC0 `model.modern_arm_chair_01` (or your own `--model .glb/.blend`) inside a sunlit apartment with pre-mounted Poly Haven props and renders an 81-frame 50° orbit MP4 plus start/mid/end `128 spp` anchors for Three-Anchor Wan 2.1 VACE 14B (`--frames 9` smoke verified live in `45.1 s`, `$0.0162` billed).
- [`examples/midnight_rangefinder.py`](examples/midnight_rangefinder.py): Zero-upload flagship quickstart matching [`sunfield.dev/skill.md`](https://sunfield.dev/skill.md) — renders a 4K vintage rangefinder on roasted walnut under tungsten + Venetian gobo, then statefully switches to cold Nordic slate concrete in `80 ms` inside the same session (`43 s` total, `$0.0155` billed).
- [`examples/sku_packshot_pipeline.py`](examples/sku_packshot_pipeline.py): Production e-commerce furniture pipeline turning one master model into 20 `2048×2048` colorways + a 48-frame 360° spin (`$0.1658` billed, [full side-by-side benchmark](https://sunfield.dev/guides/ecommerce-packshot-benchmark)).
- [`examples/reference_to_3d_pipeline.py`](examples/reference_to_3d_pipeline.py): Reference-to-3D pipeline: camera PnP (`solve_camera_pnp`), AI-mesh cleanup (`clean_ai_mesh`), `reference_image` SSIM/Edge-IoU overlay, `fork()` lookdev, and Unreal `.fbx` / Isaac Sim `.usdz` / `.glb` multi-engine export ([guide](https://sunfield.dev/guides/reference-to-3d-pipeline)).
- [`examples/gltf_packshots_agx.py`](examples/gltf_packshots_agx.py): Headless glTF-to-Cycles AgX product packshot script matching our [packshot benchmark note](https://sunfield.dev/blog/gltf-to-cycles-agx-product-packshots) (`uv run examples/gltf_packshots_agx.py`).
- [`examples/blender_45_intrinsics_aov.py`](examples/blender_45_intrinsics_aov.py): Specular-metal robotics synthetic data + exact OpenCV `K` & `R|t` calibration export matching our [robotics AOV benchmark note](https://sunfield.dev/blog/specular-metal-robotics-synthetic-data) (`uv run examples/blender_45_intrinsics_aov.py`).
- [`examples/product_studio_agent.py`](examples/product_studio_agent.py): Autonomous product-shot loop: build/upload geometry, detect and fix floating parts via `inspect()`, `fork(3)` studio lighting branches, and Cycles OptiX burst-render under `$0.50`.
- [`examples/robotics_domain_rand.py`](examples/robotics_domain_rand.py): Robotics / Physical AI synthetic dataset loop: domain-randomize tabletop scenes, filter colliding grasps via `BVHTree`, and export RGB + linear Z-depth + world normals + instance segmentation + 3D world AABB JSON.
- [`examples/claude_code_remote_mcp.md`](examples/claude_code_remote_mcp.md): Copy-paste Remote MCP configs and verification prompts for Claude Code, Cursor, Windsurf, and OpenAI Agents SDK.

---

## SunfieldBench v0.1 (`sunfieldbench/`)
A deterministic 8-task benchmark suite for evaluating 3D agents and headless Blender infrastructure on spatial correctness (`BVHTree` zero-collision, zero-floating, frustum framing coverage), automatic crash recovery, multi-branch `fork()`, AOV completeness, and metered GPU cost:

```bash
# Inspect all 8 deterministic tasks offline
uv run --with sunfield python -m sunfieldbench --list

# Run live against https://sunfield.dev
export SUNFIELD_API_KEY="sunfield_sk_..."
uv run --with sunfield python -m sunfieldbench --run --out results.json
```

### Live Measured Baseline (`2026-12-06`, `https://sunfield.dev` · RTX 3090 · 33s full suite)

| Task | Category | Result | `exec()` RTT | Cold `inspect()` | Cycles GPU-s | Cycles Cost |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `studio_product_grounding` | product_photography | PASS | 89.4 ms | 788 ms | 1.677 s | $0.000671 |
| `collision_free_tabletop` | robotics_synthetic | PASS | 96.1 ms | 1,062 ms | — | $0.000000 |
| `multi_lighting_fork` (3× `fork`) | product_photography | PASS | 85.5 ms | 608 ms | — | $0.000000 |
| `camera_framing_precision` | spatial_reasoning | PASS | 64.3 ms | 803 ms | — | $0.000000 |
| `robotics_aov_completeness` (4-pass) | robotics_synthetic | PASS | 66.5 ms | 1,227 ms | 1.706 s | $0.000682 |
| `material_roughness_sweep` | lookdev | PASS | 102.5 ms | 918 ms | 1.583 s | $0.000633 |
| `stacked_contact_geometry` | spatial_reasoning | PASS | 64.3 ms | 718 ms | — | $0.000000 |
| `budget_guardrail_probe` | infrastructure | PASS | 66.4 ms | 613 ms | 1.577 s | $0.000631 |
| **Total (`8 / 8`, 100% pass)** | — | **8 / 8** | **76.0 ms med** | **795 ms med** | **6.543 s** | **$0.002617** |

*Measured end-to-end over public HTTPS against `https://sunfield.dev` (fresh zero-egress GPU sandbox per task with pre-warmed EEVEE shader cache; Cycles OptiX 32 spp @ 512×512 billed at `$0.00040/GPU-s`).*

---

## Links & Docs
- **Zero-signup interactive 20-colorway demo:** [sunfield.dev/play](https://sunfield.dev/play)
- **Get $1.00 free GPU credits:** [sunfield.dev/login](https://sunfield.dev/login)
- **Reference-to-3D & Multi-Engine Export guide:** [sunfield.dev/guides/reference-to-3d-pipeline](https://sunfield.dev/guides/reference-to-3d-pipeline)
- **Engineering blog & benchmarks:** [sunfield.dev/blog](https://sunfield.dev/blog) ([Codex & Astra 6.3 on cloud GPUs](https://sunfield.dev/blog/running-codex-astra-blender-4k-renders-on-cloud-gpus) · [20 furniture colorways in Python](https://sunfield.dev/blog/blender-furniture-colorway-automation-python) · [240-frame dolly for $0.91](https://sunfield.dev/blog/240-frame-cycles-optix-dolly-under-one-dollar) · [Unreal FBX & Isaac OpenUSD export](https://sunfield.dev/blog/blender-5-2-optix-to-unreal-fbx-isaac-usdz-api))
- **Pricing & workload cost estimator:** [sunfield.dev/pricing](https://sunfield.dev/pricing) (`$0.00025/s` interactive · `$0.00040/s` Cycles OptiX · `$5-$500` packs · Builder `$29/mo` · Studio `$199/mo` · Production `$799/mo` · `$99` migration pilot)
- **Hosted Blender MCP guide:** [sunfield.dev/guides/hosted-blender-mcp](https://sunfield.dev/guides/hosted-blender-mcp)
- **BlenderProc Cloud API guide:** [sunfield.dev/guides/blenderproc-cloud-api](https://sunfield.dev/guides/blenderproc-cloud-api)
- **Agent operating manual:** [sunfield.dev/skill.md](https://sunfield.dev/skill.md) · [llms.txt](https://sunfield.dev/llms.txt)
- **Browse 149 CC0 Poly Haven assets:** [sunfield.dev/assets](https://sunfield.dev/assets)

## License
MIT © 2026 Strange Metal, Inc. (`Camera_01` and `pocket_watch` proof renders use CC0 assets from Poly Haven.)
