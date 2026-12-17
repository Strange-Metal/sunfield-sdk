"""Official MCP server for Sunfield.

Exposes Sunfield's cloud 3D sandbox & Cycles render burst primitives as native MCP tools.
Notably, `sunfield_inspect` returns BOTH structured spatial telemetry JSON AND native
MCP `ImageContent` (base64 PNGs), letting multimodal agents directly see rendered views
and self-correct framing, collisions, and floating objects in a single tool call.
"""

from __future__ import annotations

import base64
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from mcp.types import ImageContent, TextContent
from sunfield import Sunfield

try:
    from mcp.server.mcpserver import MCPServer as _MCPServer
except ImportError:
    from mcp.server.fastmcp import FastMCP as _MCPServer  # type: ignore[assignment]

mcp = _MCPServer(
    "sunfield",
    instructions=(
        "Sunfield provides stateful headless Blender 3D sandboxes with fast visual/spatial "
        "inspection (`sunfield_inspect`) and elastic Cycles GPU burst (`sunfield_render`). "
        "Workflow: create_session -> exec(bpy code) -> inspect(views + spatial telemetry) -> "
        "iterate or fork() -> render(max_cost_usd) -> close_session."
    ),
)

_client_override: Sunfield | None = None
_client_lock = threading.Lock()
_cached_client: tuple[tuple[str, str], Sunfield] | None = None


def set_client_override(client: Sunfield | None) -> None:
    """Inject a custom Sunfield client (used by integration tests)."""
    global _client_override
    _client_override = client


def _get_client() -> Sunfield:
    global _cached_client
    if _client_override is not None:
        return _client_override
    key = (os.environ["SUNFIELD_API_KEY"], os.environ.get("SUNFIELD_BASE_URL", "https://sunfield.dev"))
    with _client_lock:
        if _cached_client is not None and _cached_client[0] == key:
            return _cached_client[1]
        if _cached_client is not None:
            _cached_client[1].close()
        client = Sunfield(api_key=key[0], base_url=key[1])
        _cached_client = (key, client)
        return client


@mcp.tool()
def sunfield_balance() -> str:
    """Return the current Sunfield account credit balance (USD) and recent ledger entries."""
    bal = _get_client().balance()
    return json.dumps(bal.model_dump(), indent=2)


@mcp.tool()
def sunfield_create_session(preset: str = "studio", pool: str = "interactive") -> str:
    """Create a warm, isolated headless Blender 3D sandbox session.

    Args:
        preset: Initial scene preset ('studio', 'empty', or 'default').
        pool: Worker pool ('interactive' or 'cycles').
    """
    sess = _get_client().sessions.create(preset=preset, pool=pool)
    return json.dumps(
        {
            "session_id": sess.session_id,
            "worker_id": sess.worker_id,
            "preset": sess.preset,
        },
        indent=2,
    )


@mcp.tool()
def sunfield_list_sessions() -> str:
    """List active and recent Blender sandbox sessions for the current account."""
    return json.dumps(_get_client().sessions.list(), indent=2)


@mcp.tool()
def sunfield_exec(session_id: str, code: str, timeout_s: float = 30.0) -> str:
    """Execute Python (`bpy`) code inside a live Blender session with crash auto-recovery.

    Returns stdout, stderr, structured traceback on error, and `scene_diff`
    (`added`, `removed`, `modified` object names).
    """
    res = _get_client().sessions.get(session_id).exec(code, timeout_s=timeout_s)
    return json.dumps(res.model_dump(), indent=2)


@mcp.tool()
def sunfield_inspect(
    session_id: str,
    views: list[str] | None = None,
    passes: list[str] | None = None,
    width: int = 512,
    height: int = 512,
    reference_image: str | None = None,
    reference_compare: list[str] | None = None,
    include_images: bool = True,
) -> list[TextContent | ImageContent]:
    """Render fast multi-view EEVEE previews + spatial telemetry (bounds, framing, collisions, floating objects).

    Supports conditioning passes ('clay', 'edges', 'depth', 'normals') and optional reference_image comparison
    ('side_by_side', 'overlay', 'diff') returning SSIM and edge-IoU alignment telemetry alongside PNG images.
    """
    client = _get_client()
    res = client.sessions.get(session_id).inspect(
        views=views or ["camera", "iso_3q"],
        passes=passes or ["rgb"],
        resolution=(width, height),
        reference_image=reference_image,
        reference_compare=reference_compare,
    )

    summary: dict[str, Any] = {
        "ok": res.ok,
        "duration_ms": res.duration_ms,
        "telemetry": res.telemetry,
        "reference_match": res.reference_match,
        "artifacts": [a.model_dump() for a in res.artifacts],
        "error": res.error,
    }
    blocks: list[TextContent | ImageContent] = [
        TextContent(type="text", text=json.dumps(summary, indent=2))
    ]

    if include_images and res.ok and res.artifacts:
        if len(res.artifacts) == 1:
            raws = [client.download_artifact(res.artifacts[0].artifact_id)]
        else:
            with ThreadPoolExecutor(max_workers=min(8, len(res.artifacts))) as pool:
                raws = list(pool.map(lambda a: client.download_artifact(a.artifact_id), res.artifacts))
        for png_bytes in raws:
            blocks.append(
                ImageContent(
                    type="image",
                    data=base64.b64encode(png_bytes).decode("ascii"),
                    mimeType="image/png",
                )
            )
    return blocks


@mcp.tool()
def sunfield_fork(session_id: str, count: int = 2) -> str:
    """Branch a live scene into `count` independent child sessions for parallel exploration."""
    children = _get_client().sessions.get(session_id).fork(count=count)
    return json.dumps(
        {
            "source_session_id": session_id,
            "session_ids": [c.session_id for c in children],
        },
        indent=2,
    )


@mcp.tool()
def sunfield_render(
    session_id: str,
    engine: str = "cycles",
    samples: int = 64,
    width: int = 1024,
    height: int = 1024,
    frames: list[int] | None = None,
    aov_passes: list[str] | None = None,
    max_cost_usd: float = 1.0,
) -> str:
    """Burst-render final photorealistic or ground-truth AOV frames on OptiX GPUs.

    Runs an automatic pre-flight sample probe and aborts if projected cost > `max_cost_usd`.
    """
    res = _get_client().sessions.get(session_id).render(
        engine=engine,
        samples=samples,
        resolution=(width, height),
        frames=frames or [1],
        aov_passes=aov_passes or ["rgb"],
        max_cost_usd=max_cost_usd,
    )
    return json.dumps(res.model_dump(), indent=2)


@mcp.tool()
def sunfield_fetch_file(
    session_id: str,
    url: str,
    filename: str | None = None,
    subdir: str | None = None,
    extract: bool = False,
) -> str:
    """Stage a public HTTPS asset or reference photo into a live session without opening sandbox egress."""
    res = _get_client().sessions.get(session_id).fetch_file(
        url,
        filename=filename,
        subdir=subdir,
        extract=extract,
    )
    return json.dumps(res.model_dump(), indent=2)


@mcp.tool()
def sunfield_export(
    session_id: str,
    format: str = "glb",
    target_engine: str = "blender",
    max_texture_res: int | None = None,
    pack_textures: bool = True,
) -> str:
    """Export the live scene to blend, glb, fbx, usd, usdc, or usdz with engine presets and optional texture budget."""
    client = _get_client()
    body: dict[str, object] = {
        "format": format,
        "target_engine": target_engine,
        "pack_textures": pack_textures,
    }
    if max_texture_res is not None:
        body["max_texture_res"] = max_texture_res
    data = client._request(
        "POST",
        f"/v1/sessions/{session_id}/export",
        json=body,
        timeout=150.0,
    )
    return json.dumps(data, indent=2)


@mcp.tool()
def sunfield_close_session(session_id: str) -> str:
    """Terminate a Blender sandbox session and settle its final compute charge."""
    res = _get_client().sessions.get(session_id).close()
    return json.dumps(res, indent=2)


def main() -> None:
    mcp.run(transport=os.environ.get("SUNFIELD_MCP_TRANSPORT", "stdio"))


if __name__ == "__main__":
    main()
