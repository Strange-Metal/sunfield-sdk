# `sunfield-mcp` MCP Server

Give Claude Code, Cursor, Windsurf, Codex, or any MCP client isolated headless Blender 5.2.5 LTS GPU sandboxes with visual feedback (`ImageContent` + spatial JSON), OpenUSD/FBX export, and metered Cycles OptiX rendering.

## Hosted Remote MCP (`https://sunfield.dev/mcp`)

No local Python or Blender installation needed. Sunfield hosts Streamable HTTP Remote MCP with OAuth 2.1 ($1.00 free compute, no credit card) and all 18 tools:

```bash
claude mcp add --transport http sunfield https://sunfield.dev/mcp
```

## Local `stdio` Bridge (`sunfield-mcp`)

For MCP hosts that only support local `stdio` servers:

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

Claim a free $1.00 trial API key at [sunfield.dev/login](https://sunfield.dev/login). See [sunfield.dev/mcp-server](https://sunfield.dev/mcp-server) for the full 18-tool reference and [sunfield.dev/pricing](https://sunfield.dev/pricing) for GPU rates.

<!-- mcp-name: dev.sunfield/sunfield -->
mcp-name: dev.sunfield/sunfield
