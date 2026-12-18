# Parametric Furniture Studio (Codex & Claude Code Skill)

Design a bespoke piece of furniture from one millimeter-accurate JSON specification, verify ergonomic clearances and timber sag in Python, and render consistent multi-angle photoreal Blender 5.2 Cycles views (hero room shot, joinery macro, open cable-trough & drawer cutaway, and telephoto front elevation) from the **exact same 3D model**.

![Tobacco Walnut and Aged Brass Studio Desk: 4 synchronized Blender 5.2 Cycles views rendered on Sunfield RTX 3090 in 12.39 GPU-s ($0.00496)](assets/walnut-desk-4views.jpg)

*Above: all 4 synchronized `1280×960 @ 96 spp` Cycles OptiX views of `examples/walnut_desk.json` rendered live on Sunfield (`12.39 GPU-s`, **`$0.00496`**, `29s` end-to-end).*

Works standalone with **local Blender 5.2+** or zero-install on hosted cloud RTX GPUs via [Sunfield](https://sunfield.dev).

## Install as an Agent Skill

```bash
mkdir -p "$HOME/.agents/skills"
cp -r skills/parametric-furniture-studio "$HOME/.agents/skills/"
```

## 1. Run Deterministic Clearance & Beam Sag Checks (No Blender Needed)

```bash
python3 scripts/check_ergonomics_and_sag.py examples/walnut_desk.json
```

Verifies:
- Chair arm clearance under the apron (`>= 15 mm`)
- Knee bay opening between side drawer units (`>= 60 mm` margin)
- Hidden cable trough internal headroom over power bricks (`>= 25 mm`)
- Conservative unstiffened European walnut midspan deflection (`<= L/500`)

## 2. Render All 4 Synchronized Views From One `.blend`

### Option A: Local Blender 5.2+
```bash
blender --background --python scripts/build_desk_blender.py -- \
  --spec examples/walnut_desk.json \
  --out ./renders
```

### Option B: Hosted RTX GPU via Sunfield (Zero Local Blender Install)
```bash
export SUNFIELD_API_KEY="sunfield_sk_..."  # $1.00 free starter credit at https://sunfield.dev/login
uv run --with sunfield python scripts/render_on_sunfield.py \
  --spec examples/walnut_desk.json \
  --out ./renders
```

Or connect Sunfield's Remote MCP directly inside Claude Code:
```bash
claude mcp add --transport http sunfield https://sunfield.dev/mcp
```
