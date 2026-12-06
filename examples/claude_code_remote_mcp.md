# Hosted Remote MCP Setup (Claude Code, Cursor, Windsurf, OpenAI Agents SDK)

Sunfield exposes a zero-install Streamable HTTP Remote MCP server at **`https://sunfield.dev/mcp`** with OAuth 2.1 + PKCE and **$1.00 in free GPU credits** (no local Blender or GPU required).

## 1. Claude Code
```bash
claude mcp add --transport http sunfield https://sunfield.dev/mcp
```
Restart or run `/mcp` — Claude Code opens a browser tab to authorize via OAuth 2.1 and instantly activates all 15 `sunfield_*` tools.

## 2. Cursor / Windsurf / VS Code (`mcp.json`)
```json
{
  "mcpServers": {
    "sunfield": {
      "url": "https://sunfield.dev/mcp"
    }
  }
}
```
For CI or headless environments with a static Bearer key (claimed at [sunfield.dev/start](https://sunfield.dev/start)):
```json
{
  "mcpServers": {
    "sunfield": {
      "url": "https://sunfield.dev/mcp",
      "headers": {
        "Authorization": "Bearer ${SUNFIELD_API_KEY}"
      }
    }
  }
}
```

## 3. Verification Prompt
Paste this into Claude Code or Cursor to verify the entire create → stage CC0 assets → inspect → Cycles OptiX loop in ~30 seconds:

> Use Sunfield to search CC0 studio HDRIs and oak wood materials, stage them into a warm studio sandbox, build a brushed-brass espresso tamper resting cleanly on an oak countertop, inspect camera + iso_3q views until collisions and floating_objects are empty, and render a 1080p Cycles OptiX hero shot under $0.05. Close the session when done.
