"""Deterministic scorer and live runner for SunfieldBench v0.1."""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from typing import Any

from .tasks import BENCHMARK_TASKS, BenchTask


@dataclass
class TaskOutcome:
    task_id: str
    category: str
    passed: bool
    checks: dict[str, bool]
    exec_ms: float
    inspect_ms: float
    cycles_gpu_s: float
    cost_usd: float
    error: str | None = None


@dataclass
class BenchReport:
    version: str
    passed: int
    total: int
    pass_rate: float
    total_gpu_s: float
    total_cost_usd: float
    outcomes: list[TaskOutcome]

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version,
            "passed": self.passed,
            "total": self.total,
            "pass_rate": round(self.pass_rate, 4),
            "total_gpu_s": round(self.total_gpu_s, 3),
            "total_cost_usd": round(self.total_cost_usd, 6),
            "outcomes": [asdict(o) for o in self.outcomes],
        }


def score_telemetry(
    task: BenchTask,
    telemetry: dict[str, Any],
    produced_passes: set[str],
    *,
    render_ok: bool = True,
    fork_ok: bool = True,
) -> tuple[bool, dict[str, bool]]:
    """Score a task purely deterministically from Sunfield inspect() telemetry and artifacts."""
    collisions = telemetry.get("collisions") or []
    floating = telemetry.get("floating_objects") or []
    objects = telemetry.get("objects") or []
    hero_meshes = [
        o for o in objects if o.get("type") == "MESH" and o.get("name") != "StudioFloor"
    ]
    if hero_meshes:
        max_cov = max(float(o.get("screen_coverage_pct") or 0.0) for o in hero_meshes) / 100.0
        any_visible = any(bool(o.get("visible_in_camera")) for o in hero_meshes)
        any_clipped = any(bool(o.get("clipped_by_frustum")) for o in hero_meshes)
        framing_ok = any_visible and not any_clipped and max_cov >= task.min_framing_coverage
    else:
        framing = telemetry.get("framing") or {}
        coverage = float(framing.get("coverage", 0.0) or 0.0)
        framing_ok = coverage >= task.min_framing_coverage if framing else True

    checks = {
        "passes_complete": set(task.required_passes).issubset(produced_passes),
        "zero_collisions": (len(collisions) == 0) if task.require_zero_collisions else True,
        "zero_floating": (len(floating) == 0) if task.require_zero_floating else True,
        "framing_ok": framing_ok,
        "render_ok": render_ok,
        "fork_ok": fork_ok,
    }
    return all(checks.values()), checks


def run_benchmark(
    api_key: str,
    *,
    base_url: str = "https://sunfield.dev",
    task_ids: set[str] | None = None,
) -> BenchReport:
    """Execute SunfieldBench live against a Sunfield control plane."""
    from sunfield import Sunfield

    selected = [t for t in BENCHMARK_TASKS if task_ids is None or t.task_id in task_ids]
    outcomes: list[TaskOutcome] = []

    with Sunfield(api_key=api_key, base_url=base_url, timeout=180.0) as sf:
        for task in selected:
            exec_ms = 0.0
            inspect_ms = 0.0
            cycles_gpu_s = 0.0
            cost_usd = 0.0
            try:
                with sf.sessions.create(preset="studio") as s:
                    t0 = time.perf_counter()
                    ex = s.exec(task.bpy_setup)
                    exec_ms = (time.perf_counter() - t0) * 1000.0
                    if not ex.ok:
                        raise RuntimeError(ex.stderr or "exec failed")

                    ins = s.inspect(
                        views=["camera"],
                        passes=list(task.required_passes),
                        resolution=(512, 512),
                    )
                    inspect_ms = ins.duration_ms
                    produced_passes = {a.pass_name for a in ins.artifacts}

                    fork_ok = True
                    if task.fork_branches > 0:
                        branches = s.fork(count=task.fork_branches)
                        try:
                            fork_ok = len(branches) == task.fork_branches
                        finally:
                            for b in branches:
                                b.close()

                    render_ok = True
                    if task.render_cycles:
                        ren = s.render(
                            engine="cycles",
                            samples=32,
                            resolution=(512, 512),
                            aov_passes=["rgb"],
                            max_cost_usd=task.max_cost_usd,
                        )
                        cycles_gpu_s = ren.actual_gpu_s
                        cost_usd = ren.actual_cost_usd
                        render_ok = ren.status == "completed" and bool(ren.artifacts)

                    passed, checks = score_telemetry(
                        task,
                        ins.telemetry,
                        produced_passes,
                        render_ok=render_ok,
                        fork_ok=fork_ok,
                    )
                    outcomes.append(
                        TaskOutcome(
                            task_id=task.task_id,
                            category=task.category,
                            passed=passed,
                            checks=checks,
                            exec_ms=round(exec_ms, 1),
                            inspect_ms=round(inspect_ms, 1),
                            cycles_gpu_s=round(cycles_gpu_s, 3),
                            cost_usd=round(cost_usd, 6),
                        )
                    )
            except Exception as exc:  # noqa: BLE001
                outcomes.append(
                    TaskOutcome(
                        task_id=task.task_id,
                        category=task.category,
                        passed=False,
                        checks={},
                        exec_ms=round(exec_ms, 1),
                        inspect_ms=round(inspect_ms, 1),
                        cycles_gpu_s=round(cycles_gpu_s, 3),
                        cost_usd=round(cost_usd, 6),
                        error=str(exc),
                    )
                )

    passed_count = sum(1 for o in outcomes if o.passed)
    total = len(outcomes)
    return BenchReport(
        version="0.1.0",
        passed=passed_count,
        total=total,
        pass_rate=(passed_count / total) if total else 0.0,
        total_gpu_s=sum(o.cycles_gpu_s for o in outcomes),
        total_cost_usd=sum(o.cost_usd for o in outcomes),
        outcomes=outcomes,
    )
