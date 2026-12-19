# `sunfield` Python SDK

Official Python SDK for [Sunfield](https://sunfield.dev): persistent headless Blender 5.2.5 LTS GPU sandboxes, multi-view EEVEE inspection with `BVHTree` collision checks, 149 CC0 Poly Haven assets, scene forking, OpenUSD/FBX export, and metered Cycles OptiX rendering behind hard `max_cost_usd` caps.

## Quickstart

New accounts include **$1.00 in free compute** (no credit card required) at [sunfield.dev/login](https://sunfield.dev/login).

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
        s.exec("load_hdri('assets/hdri.brown_photostudio_02/brown_photostudio_02_2k.hdr', strength=1.2)")
        check = s.inspect(views=["camera", "iso_3q"], passes=["rgb", "depth", "normals"])
        render = s.render(engine="cycles", samples=64, resolution=(1920, 1080), max_cost_usd=0.05)
        render.save_all(sf, "./outputs/hero")
```

## Links

- Live demos: [sunfield.dev/play/rangefinder](https://sunfield.dev/play/rangefinder) · [sunfield.dev/play](https://sunfield.dev/play)
- Hosted Remote MCP (`https://sunfield.dev/mcp`, 18 tools): [sunfield.dev/mcp-server](https://sunfield.dev/mcp-server)
- Documentation: [sunfield.dev/docs](https://sunfield.dev/docs) · [sunfield.dev/pricing](https://sunfield.dev/pricing)
- Examples & SunfieldBench: [github.com/Strange-Metal/sunfield-sdk](https://github.com/Strange-Metal/sunfield-sdk)
