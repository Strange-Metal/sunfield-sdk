# Sunfield MCP Server Installation Guide (`llms-installation.md`)

Sunfield provides hosted headless Blender 5.2.5 LTS GPU sandboxes with 19 Remote MCP tools over Streamable HTTP (`https://sunfield.dev/mcp`), persistent OptiX BVH caching, 225 zero-copy CC0 Poly Haven assets, and active GPU-second billing (`$0.72/hr` interactive, `$1.08/hr` Cycles Standard, `$0.00` idle, `$1.00` cardless starter credit).

## Recommended: Remote Streamable HTTP (Zero Local Blender Install)

Add the following entry to your MCP client configuration (OAuth 2.1 + PKCE runs automatically on first tool call and provisions `$1.00` free starter compute credit):

### Cline / Roo Code (`cline_mcp_settings.json`)

```json
{
  "mcpServers": {
    "sunfield": {
      "type": "streamableHttp",
      "url": "https://sunfield.dev/mcp"
    }
  }
}
```

### Claude Code

```bash
claude mcp add --transport http sunfield https://sunfield.dev/mcp
```

### Cursor (`.cursor/mcp.json`) & Antigravity (`~/.gemini/config/mcp_config.json`)

```json
{
  "mcpServers": {
    "sunfield": {
      "url": "https://sunfield.dev/mcp"
    }
  }
}
```

### Codex CLI

```bash
codex mcp add sunfield --url https://sunfield.dev/mcp
codex mcp login sunfield
```

### OpenCode

```bash
opencode mcp add sunfield --global --url https://sunfield.dev/mcp
opencode mcp auth sunfield
```

### VS Code (`.vscode/mcp.json`)

```json
{
  "servers": {
    "sunfield": {
      "type": "http",
      "url": "https://sunfield.dev/mcp"
    }
  }
}
```

### Zed (`settings.json`)

```json
{
  "context_servers": {
    "sunfield": {
      "url": "https://sunfield.dev/mcp"
    }
  }
}
```

## Optional: Local STDIO Bridge (`uvx`)

If your MCP client only supports STDIO transports:

1. Create a free `$1.00` trial API key at `https://sunfield.dev/login` (or `POST https://sunfield.dev/v1/signup` with `{"email": "you@company.com"}`).
2. Configure your MCP client:

```json
{
  "mcpServers": {
    "sunfield": {
      "command": "uvx",
      "args": ["sunfield-mcp"],
      "env": {
        "SUNFIELD_API_KEY": "sunfield_sk_..."
      }
    }
  }
}
```

## Verify Installation

Call `sunfield_balance` to confirm authentication, then run the 60-second bootstrap checklist at `https://sunfield.dev/quickstart.txt`.
