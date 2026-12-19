# `sunfield-mcp` — Official Sunfield MCP Server
[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-strange-metal-sunfield-sdk-fdeaaa9a/badge.svg)](https://www.tensorblock.co/mcp/servers/github-strange-metal-sunfield-sdk-fdeaaa9a)


[![Sunfield — Headless Blender GPU Sandboxes & Cycles OptiX Rendering MCP connector – tool definition quality and endpoint health on Glama](https://glama.ai/mcp/connectors/dev.sunfield/sunfield/badges/score.svg)](https://glama.ai/mcp/connectors/dev.sunfield/sunfield)

Give Claude Code, Cursor, Windsurf, Codex, or any MCP-compatible agent isolated headless Blender 4.5 GPU sandboxes with visual feedback (`ImageContent` + spatial JSON) and elastic Cycles OptiX burst rendering.

## Recommended: Zero-Install Hosted Remote MCP (`https://sunfield.dev/mcp`)

No local Python or Blender installation needed — Sunfield hosts Streamable HTTP Remote MCP with 1-click OAuth 2.1 (`$1.00` free trial, no credit card) and all 15 tools (including CC0 asset contact sheets and in-chat Stripe top-ups via `sunfield_topup`):

```bash
claude mcp add --transport http sunfield https://sunfield.dev/mcp
```

## Local `stdio` Server (`sunfield-mcp`)

If your MCP client only supports local `stdio` servers:

```json
{
  "mcpServers": {
    "sunfield": {
      "command": "uvx",
      "args": ["sunfield-mcp"],
      "env": {
        "SUNFIELD_API_KEY": "sunfield_sk_...",
        "SUNFIELD_BASE_URL": "https://sunfield.dev"
      }
    }
  }
}
```

Get a free `$1.00` trial API key at [sunfield.dev/login](https://sunfield.dev/login). See [sunfield.dev/mcp-server](https://sunfield.dev/mcp-server) for the full 15-tool Remote MCP reference, [sunfield.dev/blog](https://sunfield.dev/blog) for engineering benchmarks, and [sunfield.dev/pricing](https://sunfield.dev/pricing) for rates and capacity plans.

## Local `stdio` Tools

| Tool | Description |
| :--- | :--- |
| `sunfield_balance` | Check credit balance (USD) & recent ledger entries |
| `sunfield_create_session` | Claim a warm headless Blender sandbox (`studio`, `empty`, `default`) |
| `sunfield_list_sessions` | List active & recent sessions |
| `sunfield_exec` | Execute `bpy` code with automatic crash recovery & `SceneDiff` |
| `sunfield_inspect` | Multi-view EEVEE preview returning **native MCP `ImageContent` PNGs + spatial telemetry JSON** (bounds, framing, BVH collisions, floating objects) |
| `sunfield_fork` | Branch scene state into N parallel child sessions |
| `sunfield_render` | Burst-render Cycles OptiX frames with pre-flight cost probe & `max_cost_usd` cap |
| `sunfield_close_session` | Close session & settle exact active GPU-seconds |

<!-- mcp-name: dev.sunfield/sunfield -->
mcp-name: dev.sunfield/sunfield
