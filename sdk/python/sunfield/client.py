"""Ergonomic Python client for the Sunfield Control Plane API."""

from __future__ import annotations

import os
import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

from .models import Balance, ExecResult, InspectResult, RenderResult, SessionFile, StashItem

_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _safe_id(raw: str, label: str) -> str:
    val = str(raw or "").strip()
    if not _SAFE_ID_RE.match(val):
        raise ValueError(f"Invalid {label}: {raw!r}")
    return quote(val, safe="")


def _safe_rel_path(raw: str, label: str) -> str:
    val = str(raw or "").strip().lstrip("/")
    if not val or ".." in val.split("/") or "\\" in val:
        raise ValueError(f"Invalid {label}: {raw!r}")
    return quote(val, safe="/")


class SunfieldError(RuntimeError):
    def __init__(self, status_code: int, detail: str) -> None:
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"Sunfield API error ({status_code}): {detail}")


class InsufficientCreditsError(SunfieldError):
    """Raised when the account balance cannot cover the requested pre-auth hold (HTTP 402)."""


class Session:
    """Handle to a warm, stateful headless Blender sandbox session."""

    def __init__(self, client: Sunfield, session_id: str, worker_id: str = "", preset: str = "studio") -> None:
        self._client = client
        self.session_id = _safe_id(session_id, "session_id")
        self.worker_id = worker_id
        self.preset = preset
        self._closed = False

    def __enter__(self) -> Session:
        return self

    def __exit__(self, *args: object) -> None:
        if not self._closed:
            self.close()

    def exec(self, code: str, *, timeout_s: float = 30.0, checkpoint: bool = True) -> ExecResult:
        data = self._client._request(
            "POST",
            f"/v1/sessions/{self.session_id}/exec",
            json={"code": code, "timeout_s": timeout_s, "checkpoint": checkpoint},
            timeout=timeout_s + 25.0,
        )
        return ExecResult.model_validate(data)

    def inspect(
        self,
        *,
        views: list[str] | None = None,
        passes: list[str] | None = None,
        resolution: tuple[int, int] = (512, 512),
        checks: list[str] | None = None,
        engine: str = "eevee",
        cycles_samples: int = 16,
        summary_only: bool = False,
        max_objects: int = 50,
        timeout_s: float = 60.0,
    ) -> InspectResult:
        payload: dict[str, Any] = {
            "views": views or ["camera", "iso_3q"],
            "passes": passes or ["rgb"],
            "resolution": list(resolution),
            "checks": checks or ["bounds", "framing", "collisions", "floating"],
            "engine": engine,
            "cycles_samples": cycles_samples,
            "summary_only": summary_only,
            "max_objects": max_objects,
            "timeout_s": timeout_s,
        }
        data = self._client._request(
            "POST",
            f"/v1/sessions/{self.session_id}/inspect",
            json=payload,
            timeout=timeout_s + 25.0,
        )
        return InspectResult.model_validate(data)

    def upload_file(self, local_path: str | Path, filename: str | None = None) -> SessionFile:
        path = Path(local_path)
        fname = filename or path.name
        with path.open("rb") as fh:
            resp = self._client._http.post(
                f"/v1/sessions/{self.session_id}/files",
                headers={"Authorization": f"Bearer {self._client.api_key}"},
                files={"file": (fname, fh, "application/octet-stream")},
                data={"filename": fname},
                timeout=180.0,
            )
        if resp.status_code >= 400:
            raise SunfieldError(resp.status_code, resp.text)
        return SessionFile.model_validate(resp.json())

    def list_files(self) -> list[SessionFile]:
        rows = self._client._request("GET", f"/v1/sessions/{self.session_id}/files")
        return [SessionFile.model_validate(r) for r in rows]

    def delete_file(self, filename: str) -> dict[str, Any]:
        safe_name = _safe_rel_path(filename, "filename")
        return self._client._request("DELETE", f"/v1/sessions/{self.session_id}/files/{safe_name}")

    def export(self, dest: str | Path | None = None, *, format: str = "blend", timeout_s: float = 120.0) -> bytes | Path:
        if format not in {"blend", "glb"}:
            raise ValueError(f"Unsupported export format: {format!r}")
        resp = self._client._http.get(
            f"/v1/sessions/{self.session_id}/export",
            params={"format": format},
            headers={"Authorization": f"Bearer {self._client.api_key}"},
            timeout=timeout_s,
        )
        if resp.status_code >= 400:
            raise SunfieldError(resp.status_code, resp.text)
        if dest is not None:
            out = Path(dest)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(resp.content)
            return out
        return resp.content

    def save_checkpoint(self, name: str) -> dict[str, Any]:
        return self._client._request(
            "POST",
            f"/v1/sessions/{self.session_id}/checkpoints",
            json={"name": name},
            timeout=45.0,
        )

    def list_checkpoints(self) -> list[dict[str, Any]]:
        res = self._client._request("GET", f"/v1/sessions/{self.session_id}/checkpoints")
        return list(res.get("checkpoints", [])) if isinstance(res, dict) else list(res)

    def restore_checkpoint(self, name: str) -> dict[str, Any]:
        safe_name = _safe_id(name, "checkpoint name")
        return self._client._request(
            "POST",
            f"/v1/sessions/{self.session_id}/checkpoints/{safe_name}/restore",
            timeout=45.0,
        )

    def stage_assets(self, asset_ids: list[str]) -> dict[str, Any]:
        return self._client._request(
            "POST",
            f"/v1/sessions/{self.session_id}/assets",
            json={"asset_ids": list(asset_ids)},
            timeout=120.0,
        )

    def stash(self, name: str, *, format: str = "blend", timeout_s: float = 120.0) -> StashItem:
        data = self._client._request(
            "POST",
            f"/v1/sessions/{self.session_id}/stash",
            json={"name": name, "format": format},
            timeout=timeout_s,
        )
        return StashItem.model_validate(data)

    def mount_stash(self, names: list[str], *, timeout_s: float = 180.0) -> list[SessionFile]:
        data = self._client._request(
            "POST",
            f"/v1/sessions/{self.session_id}/stash/mount",
            json={"names": list(names)},
            timeout=timeout_s,
        )
        return [SessionFile.model_validate(f) for f in data.get("files", [])]

    def fork(self, count: int = 1) -> list[Session]:
        data = self._client._request(
            "POST",
            f"/v1/sessions/{self.session_id}/fork",
            json={"count": count},
            timeout=65.0,
        )
        return [
            Session(self._client, sid, worker_id=self.worker_id, preset=self.preset)
            for sid in data.get("session_ids", [])
        ]

    def estimate_render(
        self,
        *,
        engine: str = "cycles",
        samples: int = 64,
        resolution: tuple[int, int] = (1024, 1024),
        frames: list[int] | None = None,
        probe_samples: int = 8,
        max_cost_usd: float = 1.0,
        timeout_s: float = 120.0,
    ) -> dict[str, Any]:
        return self._client._request(
            "POST",
            f"/v1/sessions/{self.session_id}/render/estimate",
            json={
                "engine": engine,
                "samples": samples,
                "resolution": list(resolution),
                "frames": frames or [1],
                "probe_samples": probe_samples,
                "max_cost_usd": max_cost_usd,
                "timeout_s": timeout_s,
            },
            timeout=timeout_s + 25.0,
        )

    def render(
        self,
        *,
        engine: str = "cycles",
        samples: int = 64,
        resolution: tuple[int, int] = (1024, 1024),
        frames: list[int] | None = None,
        aov_passes: list[str] | None = None,
        use_denoising: bool = True,
        max_cost_usd: float = 1.0,
        probe_samples: int = 8,
        timeout_s: float = 300.0,
        async_mode: bool = False,
    ) -> RenderResult:
        payload = {
            "engine": engine,
            "samples": samples,
            "resolution": list(resolution),
            "frames": frames or [1],
            "aov_passes": aov_passes or ["rgb"],
            "use_denoising": use_denoising,
            "max_cost_usd": max_cost_usd,
            "probe_samples": probe_samples,
            "timeout_s": timeout_s,
            "async": async_mode,
        }
        req_timeout = 60.0 if async_mode else (timeout_s + 35.0)
        data = self._client._request(
            "POST",
            f"/v1/sessions/{self.session_id}/render",
            json=payload,
            timeout=req_timeout,
        )
        return RenderResult.model_validate(data)

    def close(self) -> dict[str, Any]:
        if self._closed:
            return {"ok": True, "session_id": self.session_id}
        self._closed = True
        return self._client._request("DELETE", f"/v1/sessions/{self.session_id}")


class _SessionsResource:
    def __init__(self, client: Sunfield) -> None:
        self._client = client

    def create(self, *, preset: str = "studio", pool: str = "interactive") -> Session:
        data = self._client._request(
            "POST",
            "/v1/sessions",
            json={"preset": preset, "pool": pool},
            timeout=60.0,
        )
        return Session(
            self._client,
            session_id=data["session_id"],
            worker_id=data.get("worker_id", ""),
            preset=data.get("preset", preset),
        )

    def list(self) -> list[dict[str, Any]]:
        return self._client._request("GET", "/v1/sessions")

    def get(self, session_id: str) -> Session:
        return Session(self._client, session_id=session_id)


class Sunfield:
    """Main Sunfield SDK client."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float = 60.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.api_key = api_key or os.environ.get("SUNFIELD_API_KEY", "")
        self.base_url = (base_url or os.environ.get("SUNFIELD_BASE_URL", "https://sunfield.dev")).rstrip("/")
        if not self.api_key:
            raise ValueError("Missing Sunfield API key. Pass api_key=... or set SUNFIELD_API_KEY.")

        self._owns_client = http_client is None
        self._http = http_client or httpx.Client(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {self.api_key}"},
            timeout=timeout,
        )
        self.sessions = _SessionsResource(self)

    def __enter__(self) -> Sunfield:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def close(self) -> None:
        if self._owns_client:
            self._http.close()

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        headers = dict(kwargs.pop("headers", {}))
        headers.setdefault("Authorization", f"Bearer {self.api_key}")
        resp = self._http.request(method, path, headers=headers, **kwargs)
        if resp.status_code >= 400:
            try:
                detail = resp.json().get("detail", resp.text)
            except Exception:
                detail = resp.text
            if resp.status_code == 402:
                raise InsufficientCreditsError(resp.status_code, str(detail))
            raise SunfieldError(resp.status_code, str(detail))
        return resp.json()

    def health(self) -> dict[str, Any]:
        resp = self._http.get("/health")
        resp.raise_for_status()
        return resp.json()

    def balance(self) -> Balance:
        return Balance.model_validate(self._request("GET", "/v1/account/balance"))

    def search_assets(
        self,
        q: str | None = None,
        *,
        kind: str | None = None,
        category: str | None = None,
        limit: int = 12,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"limit": limit}
        if q:
            params["q"] = q
        if kind:
            params["kind"] = kind
        if category:
            params["category"] = category
        return self._request("GET", "/v1/assets/search", params=params)

    def list_stash(self) -> list[StashItem]:
        rows = self._request("GET", "/v1/stash")
        return [StashItem.model_validate(r) for r in rows]

    def delete_stash(self, name: str) -> dict[str, Any]:
        safe_name = _safe_rel_path(name, "stash name")
        return self._request("DELETE", f"/v1/stash/{safe_name}")

    def get_job(self, job_id: str) -> RenderResult:
        safe_jid = _safe_id(job_id, "job_id")
        return RenderResult.model_validate(self._request("GET", f"/v1/jobs/{safe_jid}"))

    def cancel_job(self, job_id: str) -> dict[str, Any]:
        safe_jid = _safe_id(job_id, "job_id")
        return self._request("DELETE", f"/v1/jobs/{safe_jid}")

    def wait_for_job(
        self,
        job_id: str,
        *,
        poll_interval_s: float = 2.0,
        timeout_s: float = 3600.0,
        max_transient_errors: int = 8,
        on_progress: Callable[[RenderResult], None] | None = None,
    ) -> RenderResult:
        deadline = time.monotonic() + timeout_s
        consecutive_errors = 0
        while True:
            try:
                res = self.get_job(job_id)
                consecutive_errors = 0
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                consecutive_errors += 1
                if consecutive_errors > max_transient_errors or time.monotonic() >= deadline:
                    raise exc
                time.sleep(min(poll_interval_s * (2 ** min(consecutive_errors - 1, 3)), 15.0))
                continue
            except SunfieldError as exc:
                if exc.status_code not in (429, 502, 503, 504):
                    raise
                consecutive_errors += 1
                if consecutive_errors > max_transient_errors or time.monotonic() >= deadline:
                    raise
                time.sleep(min(poll_interval_s * (2 ** min(consecutive_errors - 1, 3)), 15.0))
                continue

            if on_progress is not None:
                on_progress(res)
            if res.status not in {"running", "queued", "pending"}:
                return res
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Render job {job_id} still {res.status} after {timeout_s:.1f}s")
            time.sleep(poll_interval_s)

    def download_artifact(self, artifact_id: str) -> bytes:
        safe_aid = _safe_id(artifact_id, "artifact_id")
        resp = self._http.get(
            f"/v1/artifacts/{safe_aid}",
            headers={"Authorization": f"Bearer {self.api_key}"},
        )
        if resp.status_code >= 400:
            raise SunfieldError(resp.status_code, resp.text)
        return resp.content

    def save_artifact(self, artifact_id: str, dest: str | Path) -> Path:
        path = Path(dest)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(self.download_artifact(artifact_id))
        return path

    def download_job_archive(
        self,
        job_id: str,
        dest: str | Path,
        *,
        pass_name: str | None = None,
        timeout_s: float = 300.0,
    ) -> Path:
        safe_jid = _safe_id(job_id, "job_id")
        params = {"pass_name": pass_name} if pass_name else None
        resp = self._http.get(
            f"/v1/jobs/{safe_jid}/archive.zip",
            params=params,
            headers={"Authorization": f"Bearer {self.api_key}"},
            timeout=timeout_s,
        )
        if resp.status_code >= 400:
            raise SunfieldError(resp.status_code, resp.text)
        out = Path(dest)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(resp.content)
        return out

    def download_job_video(
        self,
        job_id: str,
        dest: str | Path,
        *,
        fps: int = 24,
        crf: int = 18,
        timeout_s: float = 300.0,
    ) -> Path:
        safe_jid = _safe_id(job_id, "job_id")
        resp = self._http.get(
            f"/v1/jobs/{safe_jid}/video.mp4",
            params={"fps": fps, "crf": crf},
            headers={"Authorization": f"Bearer {self.api_key}"},
            timeout=timeout_s,
        )
        if resp.status_code >= 400:
            raise SunfieldError(resp.status_code, resp.text)
        out = Path(dest)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(resp.content)
        return out
