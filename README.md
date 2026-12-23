# Sunfield

English | [简体中文](README.zh-CN.md)

Hosted headless Blender 5.2 GPU sandboxes over Streamable HTTP MCP and Python.

[![Strange-Metal/sunfield-sdk MCP server](https://glama.ai/mcp/servers/Strange-Metal/sunfield-sdk/badges/score.svg)](https://glama.ai/mcp/servers/Strange-Metal/sunfield-sdk)

![Two Cycles OptiX renders from one persistent Sunfield session: vintage rangefinder on roasted walnut switched to Nordic slate concrete in 80 ms](assets/midnight-rangefinder-pair.jpg)

*Two 1280x1600 Cycles OptiX renders from one persistent Blender 5.2 session (`examples/midnight_rangefinder.py`): 130 ms scene build, 80 ms material and lighting swap, 43 s total, $0.0155 billed.*

## What it does

- Persistent isolated Blender 5.2.5 LTS workers on RTX GPUs (zero outbound network, sub-second crash rollback).
- Stateful `bpy` execution (2.4 ms warm RTT) and multi-view EEVEE inspection with depth, normals, and `BVHTree` collision checks.
- Scene branching (`fork()`), 225 pre-mounted CC0 Poly Haven assets, and `.blend`, `.glb`, Unreal `.fbx`, and Isaac Sim `.usdz` export.
- Active GPU-second metering behind hard `max_cost_usd` caps ($0.72/hr interactive, $1.08/hr Cycles Standard, $0.00 idle). New accounts include $1.00 in free credits.

## Remote MCP

### 1-Paste Agent Quickstart

Paste into Claude Code, Codex, Cursor, Antigravity (agy), OpenCode, VS Code, Zed, Cline, Pi, or ChatGPT:

```text
Read and follow https://sunfield.dev/quickstart.txt to connect Sunfield Cloud Blender and verify a test render.
```

### Claude Code

```bash
claude mcp add --transport http sunfield https://sunfield.dev/mcp
```

OAuth 2.1 runs automatically in your browser and exposes all 19 MCP tools.

### Cursor, Antigravity (agy), VS Code, Zed, OpenCode, Codex

```json
{
  "mcpServers": {
    "sunfield": {
      "url": "https://sunfield.dev/mcp"
    }
  }
}
```

See all 10 client configs at [sunfield.dev/mcp-server](https://sunfield.dev/mcp-server) or [`llms-install.md`](llms-install.md).

### Local STDIO bridge

```bash
export SUNFIELD_API_KEY="sunfield_sk_..."  # https://sunfield.dev/login
uvx sunfield-mcp
```

## Python SDK

```bash
uv add sunfield
export SUNFIELD_API_KEY="sunfield_sk_..."
```

```python
import os
from sunfield import Sunfield

with Sunfield(api_key=os.environ["SUNFIELD_API_KEY"]) as sf:
    with sf.sessions.create(preset="studio") as s:
        s.stage_assets(["hdri.brown_photostudio_02"])
        s.exec(
            "load_hdri('assets/hdri.brown_photostudio_02/brown_photostudio_02_2k.hdr', strength=1.2)\n"
            "bpy.ops.mesh.primitive_torus_add(location=(0, 0, 0.45), major_radius=0.45, minor_radius=0.14)"
        )

        check = s.inspect(views=["camera", "iso_3q"], passes=["rgb", "depth", "normals"])
        assert check.telemetry["collisions"] == []

        render = s.render(
            engine="cycles",
            samples=64,
            resolution=(1920, 1080),
            aov_passes=["rgb", "depth", "normals"],
            max_cost_usd=0.05,
        )
        render.save_all(sf, "./outputs/hero")
```

## Examples

| Path | Description |
| :--- | :--- |
| [`examples/midnight_rangefinder.py`](examples/midnight_rangefinder.py) | Zero-upload stateful relight pair (43 s, $0.0155) |
| [`examples/sku_packshot_pipeline.py`](examples/sku_packshot_pipeline.py) | 20 colorways at 2048px plus 48-frame 360 spin ($0.1658) |
| [`examples/alexandria_48bc/`](examples/alexandria_48bc/) | 240-frame 1080p24 Cycles flythrough with persistent BVH ($1.31) |
| [`examples/reference_to_3d_pipeline.py`](examples/reference_to_3d_pipeline.py) | Camera PnP, mesh cleanup, and Unreal `.fbx` / Isaac `.usdz` export |
| [`examples/robotics_domain_rand.py`](examples/robotics_domain_rand.py) | `BVHTree` collision filtering with RGB, depth, normals, and masks |
| [`skills/parametric-furniture-studio/`](skills/parametric-furniture-studio/) | Parametric desk design skill with beam-sag checks ($0.005) |

## SunfieldBench

8 deterministic tasks testing spatial grounding, `BVHTree` collision checks, `fork()`, AOV passes, and cost caps (`8/8 PASS` in 33 s for $0.0026 on RTX 3090; see [`sunfieldbench/`](sunfieldbench/)).

```bash
uv run --with sunfield python -m sunfieldbench --list
uv run --with sunfield python -m sunfieldbench --run --out results.json
```

## Links

- Site & docs: [sunfield.dev](https://sunfield.dev) · [Interactive demo](https://sunfield.dev/play) · [Pricing](https://sunfield.dev/pricing) · [Compare](https://sunfield.dev/compare) · [Blog](https://sunfield.dev/blog) · [MCP reference](https://sunfield.dev/mcp-server) · [`quickstart.txt`](https://sunfield.dev/quickstart.txt) · [`skill.md`](https://sunfield.dev/skill.md)

## License

MIT, Strange Metal, Inc.
