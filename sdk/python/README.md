# `sunfield` — Python SDK for Sunfield Headless Blender GPU Sandboxes

Official Python SDK for [Sunfield](https://sunfield.dev): warm, isolated headless Blender 4.5 GPU sandboxes, sub-second multi-view visual & `BVHTree` spatial inspection, 149 CC0 Poly Haven assets, scene forking, and elastic Cycles OptiX burst rendering behind hard `max_cost_usd` caps.

## Quickstart

Claim **$1.00 in free GPU credits** (no credit card required) at [sunfield.dev/login](https://sunfield.dev/login).

```bash
uv add sunfield
export SUNFIELD_API_KEY="sunfield_sk_..."
```

```python
import os
from sunfield import Sunfield

with Sunfield(api_key=os.environ["SUNFIELD_API_KEY"]) as sf:
    with sf.sessions.create(preset="studio") as s:
        s.stage_assets(["hdri.brown_photostudio_01"])
        s.exec("load_hdri('assets/hdri.brown_photostudio_01/brown_photostudio_01_2k.hdr', strength=1.2)")
        check = s.inspect(views=["camera", "iso_3q"], passes=["rgb", "depth", "normals"])
        render = s.render(engine="cycles", samples=64, resolution=(1920, 1080), max_cost_usd=0.05)
        render.save_all(sf, "./outputs/hero")
```

## Links
- Documentation & Agent Skill: [sunfield.dev/skill.md](https://sunfield.dev/skill.md)
- Hosted Remote MCP (`https://sunfield.dev/mcp`): [sunfield.dev/mcp-server](https://sunfield.dev/mcp-server)
- Engineering Blog & Benchmarks: [sunfield.dev/blog](https://sunfield.dev/blog)
- Pricing & Estimator: [sunfield.dev/pricing](https://sunfield.dev/pricing)
- Examples & SunfieldBench: [github.com/Strange-Metal/sunfield-sdk](https://github.com/Strange-Metal/sunfield-sdk)
