# The Great Library of Alexandria (48 BC) — Pure Blender 5.2 Cycles OptiX

![9-frame 1080p24 Pure Cycles OptiX motion strip of the Great Library of Alexandria](assets/alexandria-motion-strip.jpg)

A procedural Blender 5.2.5 LTS scene of the **Great Library of Alexandria (48 BC)** — 19,263 papyrus scrolls, two-tier Corinthian colonnade, carved timber scholar desks with terracotta oil lamps, a bronze armillary sphere casting real shadows across an inlaid marble compass floor, and the Pharos Lighthouse across the Mediterranean — rendered 100% in **pure Cycles OptiX** with zero AI video post-processing.

- **Interactive Three.js walkthrough + embedded 1080p24 Cycles video:** [https://sunfield.dev/alexandria](https://sunfield.dev/alexandria)
- **Self-contained CC0 `.blend` (all 80 textures & sky HDRI packed, `122 MB`):** [https://sunfield.dev/alexandria/alexandria_48bc.blend](https://sunfield.dev/alexandria/alexandria_48bc.blend)
- **Measured compute receipt (`rnd_3268f6e17c154a`):** `240` frames (`1920×1080 @ 24fps`, `48 spp`, `AgX`, OpenImageDenoise `RGB_ALBEDO_NORMAL`) on a hosted RTX 3090 in **`3,272.2 GPU-s` (`$0.98` at current Standard rate; originally billed `$1.3089`)** (~`13.3 GPU-s/frame` after BVH warmup).

## Key Engineering Lessons Baked Into `build_alexandria.py`

1. **`scene.render.use_persistent_data = True`:** Keeps the 19,263-scroll OptiX BVH and textures resident in VRAM across all 240 frames (~4× faster than rebuilding geometry per frame).
2. **`scene.cycles.sample_clamp_direct = 14.0`:** Eliminates single-pixel sun-glint fireflies on Mediterranean water ripples while keeping oil-lamp flames and bronze highlights crisp.
3. **No interior `Volume Scatter` box when `use_pass_mist = True`:** Avoids stochastic Monte Carlo volume noise leaking into Blender 5.2's Mist pass across dark interior colonnade shadows.

## Reproduce on Sunfield (`$1.00` Free Starter Credits)

Get an API key at [https://sunfield.dev/login](https://sunfield.dev/login) (`$1.00` free GPU credits — enough to run the 5-keyframe preview ~13 times).

```bash
export SUNFIELD_API_KEY="sunfield_sk_..."

# 1. Fast 5-keyframe camera collision & lighting preview (~$0.07)
uv run --with sunfield python examples/alexandria_48bc/render_flythrough.py \
  --mode preview5 --res 1280 720 --samples 48 --max-cost 0.50

# 2. Full 10-second 240-frame 1080p24 Pure Cycles Master MP4 (~$0.98 at current Standard rate)
uv run --with sunfield python examples/alexandria_48bc/render_flythrough.py \
  --mode full240 --res 1920 1080 --samples 48 --max-cost 2.50
```

| Stage | Resolution / Samples | GPU-Seconds | Billed Cost |
|---|---:|---:|---:|
| 5-Keyframe Camera Check (`rnd_8ab287cffc7f41`) | `1280×720 @ 48 spp` | `179.1 GPU-s` | `$0.0716` |
| 240-Frame 10s Cinema Master (`rnd_3268f6e17c154a`) | `1920×1080 @ 48 spp` | `3,272.2 GPU-s` | `$1.3089` |
