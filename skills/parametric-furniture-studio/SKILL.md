---
name: parametric-furniture-studio
description: Design bespoke furniture from a single parametric millimeter spec, verify ergonomic clearances and timber beam sag in Python, and render consistent multi-angle photoreal Blender 5.2 Cycles room views, open-mechanism cutaways, and 360-degree turntables locally or on hosted Sunfield cloud GPUs.
---

# Parametric Furniture Studio (Single-Model Blender 5.2 + Clearance Skill)

Design a physical piece of furniture from one parametric JSON specification so every camera angle, open-drawer cutaway, 360-degree turntable, and workshop dimension check comes from the **exact same millimeter-accurate 3D model** rather than inconsistent 2D image-generation guesses.

## Workflow

1. **Capture real room and ergonomic constraints**
   - Record target width, depth, height, chair arm height, chair width, monitor stand footprint, and largest power brick height in `examples/walnut_desk.json` (or copy it to a project-specific JSON file).
   - Never guess clearances from perspective photos.

2. **Run deterministic fit & beam sag checks before rendering**
   ```bash
   python3 scripts/check_ergonomics_and_sag.py examples/walnut_desk.json
   ```
   - Exit code `0` confirms chair arm clearance, knee bay width, hidden cable trough headroom, and conservative Euler-Bernoulli midspan sag (`L/500`).
   - If any margin fails, update dimensions or add a concealed steel/walnut stiffening apron before generating visuals or workshop RFQs.

3. **Build & render consistent multi-angle Cycles views from one parametric `.blend`**
   - **Option A (Local Blender 5.2+):**
     ```bash
     blender --background --python scripts/build_desk_blender.py -- --spec examples/walnut_desk.json --out ./renders
     ```
   - **Option B (Hosted cloud RTX GPU via Sunfield, zero local Blender install):**
     ```bash
     python3 scripts/render_on_sunfield.py --spec examples/walnut_desk.json --out ./renders
     ```
   - Or connect Sunfield Remote MCP in Claude Code (`claude mcp add --transport http sunfield https://sunfield.dev/mcp`) so your agent executes `scripts/build_desk_blender.py`, verifies zero `BVHTree` mesh intersections via `inspect()`, and renders 4 synchronized views (`room_hero`, `joinery_macro`, `cable_tray_open`, `ortho_elevation`) plus an optional 48-frame 360-degree turntable.

4. **Generate the workshop handoff package**
   - Export `.blend` / `.glb`, attach the four synchronized renders, include the `check_ergonomics_and_sag.py` output table, and explicitly mark tolerances and concealed reinforcement for the cabinetmaker to verify before cutting wood.
