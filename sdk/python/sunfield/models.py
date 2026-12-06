"""Typed response models for the Sunfield Python SDK."""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from .client import Sunfield

_SAFE_FNAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _safe_artifact_dest(out_dir: Path, view_or_frame: str, pass_name: str) -> Path:
    base = out_dir.resolve()
    v = _SAFE_FNAME_RE.sub("_", str(view_or_frame or "frame")).strip("._-") or "frame"
    p = _SAFE_FNAME_RE.sub("_", str(pass_name or "rgb")).strip("._-") or "rgb"
    if ".." in v or ".." in p:
        raise ValueError(f"Unsafe artifact filename components: {view_or_frame!r}, {pass_name!r}")
    dest = (base / f"{v}_{p}.png").resolve()
    if not dest.is_relative_to(base):
        raise ValueError(f"Resolved artifact path escapes output directory: {dest}")
    return dest


class Balance(BaseModel):
    account_id: str
    balance_usd: float
    balance_microusd: int
    recent_entries: list[dict[str, Any]] = Field(default_factory=list)


class SceneDiff(BaseModel):
    added: list[str] = Field(default_factory=list)
    removed: list[str] = Field(default_factory=list)
    modified: list[str] = Field(default_factory=list)
    object_count: int = 0


class ExecResult(BaseModel):
    ok: bool
    status: str
    stdout: str = ""
    stderr: str = ""
    traceback: str | None = None
    signal: str | None = None
    hint: str | None = None
    scene_diff: SceneDiff | None = None
    duration_ms: float = 0.0
    checkpoint_ms: float = 0.0
    recovery_ms: float | None = None


class Artifact(BaseModel):
    artifact_id: str
    view_or_frame: str
    pass_name: str
    url: str
    size_bytes: int
    kind: str = "render"
    session_id: str | None = None
    job_id: str | None = None
    created_at: float | None = None

    @property
    def view(self) -> str:
        return self.view_or_frame


class SessionFile(BaseModel):
    file_id: str
    session_id: str
    filename: str
    worker_path: str
    content_type: str = "application/octet-stream"
    size_bytes: int = 0
    sha256: str = ""
    created_at: float = 0.0


class StashItem(BaseModel):
    stash_id: str
    name: str
    content_type: str = "application/octet-stream"
    size_bytes: int = 0
    sha256: str = ""
    created_at: float = 0.0
    updated_at: float = 0.0


class InspectResult(BaseModel):
    ok: bool
    artifacts: list[Artifact] = Field(default_factory=list)
    telemetry: dict[str, Any] | None = None
    duration_ms: float = 0.0
    error: str | None = None

    def save_all(self, client: Sunfield, output_dir: str | Path) -> list[Path]:
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        if not self.artifacts:
            return []
        targets = [(art, _safe_artifact_dest(out, art.view_or_frame, art.pass_name)) for art in self.artifacts]

        def _fetch(item: tuple[Artifact, Path]) -> Path:
            art, dest = item
            dest.write_bytes(client.download_artifact(art.artifact_id))
            return dest

        if len(targets) == 1:
            return [_fetch(targets[0])]
        with ThreadPoolExecutor(max_workers=min(8, len(targets))) as pool:
            return list(pool.map(_fetch, targets))


class RenderResult(BaseModel):
    job_id: str
    ok: bool
    status: str
    engine: str
    device: str = ""
    frames_rendered: int = 0
    probe: dict[str, Any] | None = None
    progress: dict[str, Any] | None = None
    artifacts: list[Artifact] = Field(default_factory=list)
    actual_gpu_s: float = 0.0
    actual_cost_usd: float = 0.0
    poll_url: str | None = None
    archive_url: str | None = None
    video_url: str | None = None
    error: str | None = None

    @property
    def cost_usd(self) -> float:
        return self.actual_cost_usd

    @property
    def gpu_seconds(self) -> float:
        return self.actual_gpu_s

    def save_all(self, client: Sunfield, output_dir: str | Path) -> list[Path]:
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        if not self.artifacts:
            return []
        targets = [(art, _safe_artifact_dest(out, art.view_or_frame, art.pass_name)) for art in self.artifacts]

        def _fetch(item: tuple[Artifact, Path]) -> Path:
            art, dest = item
            dest.write_bytes(client.download_artifact(art.artifact_id))
            return dest

        if len(targets) == 1:
            return [_fetch(targets[0])]
        with ThreadPoolExecutor(max_workers=min(8, len(targets))) as pool:
            return list(pool.map(_fetch, targets))
