"""SunfieldBench v0.1 — Deterministic 3D Agent & Headless Blender Evaluation Suite."""

from .runner import BenchReport, TaskOutcome, run_benchmark, score_telemetry
from .tasks import BENCHMARK_TASKS, BenchTask

__all__ = [
    "BENCHMARK_TASKS",
    "BenchReport",
    "BenchTask",
    "TaskOutcome",
    "run_benchmark",
    "score_telemetry",
]
